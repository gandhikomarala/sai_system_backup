import os
import uuid
import asyncio
import logging
from src.core.config import PipelineConfig
from src.core.schemas import RenderJobState, Script
from src.engines.story_engine import StoryEngine
from src.engines.prompt_engine import PromptEngine
from src.engines.image_engine import ImageEngine
from src.engines.video_engine import VideoEngine
from src.engines.voice_engine import VoiceEngine
from src.engines.editing_engine import EditingEngine
from src.engines.uploader_engine import UploaderEngine
from src.utils.validators import FaceConsistencyVerifier, QualityGates

logger = logging.getLogger("PipelineLogger")

class VideoGenerationOrchestrator:
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.story_engine = StoryEngine(config)
        self.prompt_engine = PromptEngine(config)
        self.image_engine = ImageEngine(config)
        self.video_engine = VideoEngine(config)
        self.voice_engine = VoiceEngine(config)
        self.editing_engine = EditingEngine(config)
        self.uploader_engine = UploaderEngine(config)
        self.face_verifier = FaceConsistencyVerifier()

    async def execute_pipeline(self, raw_story: str) -> RenderJobState:
        job_id = f"job_{uuid.uuid4().hex[:8]}"
        state = RenderJobState(job_id=job_id, status="PENDING")
        logger.info(f"=== Starting Pipeline execution for Job: {job_id} ===")

        try:
            # 1. Script Generation (Agent 1 & 2)
            state.status = "GENERATING_SCRIPT"
            logger.info("[Orchestrator] Step 1/12: Calling Story Selector & Writer Agents...")
            script = await self.story_engine.generate_script(raw_story)
            state.script = script
            logger.info(f"[Orchestrator] Structured Script created: {script.project_title}")

            # 2. Prompt Optimization (Agent 3 & 4)
            logger.info("[Orchestrator] Step 3/4: Optimizing image prompts for consistency...")
            char_ref = self.config.get("characters")[0]["description"]
            optimized_script = self.prompt_engine.optimize_prompts(script, char_ref)
            state.script = optimized_script

            # 3. Base Image & Audio & Voice Generation (Agent 5, 7, 8 in parallel)
            # Generating assets for 7 scenes: image, video, audio
            state.status = "GENERATING_ASSETS"
            logger.info("[Orchestrator] Step 5/7/8: Dispatching async asset generations...")
            
            image_tasks = []
            audio_tasks = []
            
            # Setup folders
            cache_dir = os.path.join(self.config.get("pipeline.cache_directory", "cache"), job_id)
            os.makedirs(cache_dir, exist_ok=True)

            for scene in optimized_script.scenes:
                scene_num = scene.scene_number
                img_path = os.path.join(cache_dir, f"scene_{scene_num}.png")
                aud_path = os.path.join(cache_dir, f"scene_{scene_num}.wav")
                
                # Image tasks
                image_tasks.append(
                    self.image_engine.generate_image(
                        prompt=scene.image_prompt,
                        seed=2026,
                        negative_prompt="blurry, low quality, bad anatomy, deformed",
                        output_path=img_path
                    )
                )
                
                # Audio tasks
                audio_tasks.append(
                    self.voice_engine.generate_voiceover(
                        text=scene.voiceover_script,
                        output_path=aud_path
                    )
                )

            # Await all image and audio files in parallel
            logger.info("[Orchestrator] Launching parallel image and audio pipelines...")
            image_paths = await asyncio.gather(*image_tasks)
            audio_paths = await asyncio.gather(*audio_tasks)

            # Map results to state
            for idx, scene in enumerate(optimized_script.scenes):
                state.generated_images[scene.scene_number] = image_paths[idx]
                state.generated_audio[scene.scene_number] = audio_paths[idx]

            # 4. Consistency Verification (Agent 6)
            logger.info("[Orchestrator] Step 6: Verifying facial consistency gates...")
            ref_face = self.config.get("characters")[0]["face_reference"]
            for s_num, img_p in state.generated_images.items():
                score = self.face_verifier.verify_face(img_p, ref_face)
                if score < 0.75:
                    logger.warning(f"[Orchestrator] Face similarity low in scene {s_num}: {score}")
                else:
                    logger.info(f"[Orchestrator] Face consistency passed for scene {s_num}: {score}")

            # 5. Video Animation (Agent 7)
            logger.info("[Orchestrator] Step 7: Generating video animations from scene images...")
            video_tasks = []
            for scene in optimized_script.scenes:
                s_num = scene.scene_number
                vid_path = os.path.join(cache_dir, f"scene_{s_num}.mp4")
                img_path = state.generated_images[s_num]
                
                video_tasks.append(
                    self.video_engine.animate_image(
                        image_path=img_path,
                        motion_prompt=scene.animation_prompt,
                        duration=scene.duration,
                        output_path=vid_path
                    )
                )
            
            video_paths = await asyncio.gather(*video_tasks)
            for idx, scene in enumerate(optimized_script.scenes):
                state.generated_videos[scene.scene_number] = video_paths[idx]

            # 6. Video Compilation (Agent 9 & 10)
            state.status = "EDITING"
            logger.info("[Orchestrator] Step 9/10: Running Video Editing & Subtitle Burn Engine...")
            final_video = await self.editing_engine.compile_video(state, self.config.raw_data)
            logger.info(f"[Orchestrator] Visual compile finished: {final_video}")

            # 7. Quality Gates (Agent 11)
            logger.info("[Orchestrator] Step 11: Validating structural specifications...")
            qc_report = QualityGates.verify_final_video(final_video)
            logger.info(f"[Orchestrator] Quality control report: {qc_report}")

            if not qc_report["passes_quality"]:
                raise RuntimeError(f"Quality validation failed: {qc_report['errors']}")

            # 8. Publishing / Uploader (Agent 12)
            state.status = "PUBLISHING"
            logger.info("[Orchestrator] Step 12: Uploading video to channels...")
            upload_success = await self.uploader_engine.publish_video(
                video_path=final_video,
                title=script.project_title,
                metadata={"category": "Entertainment/AI", "tags": ["short", "reel", "AI", "Leo"]}
            )

            if upload_success:
                state.status = "COMPLETED"
                logger.info(f"=== Pipeline COMPLETED successfully. File: {final_video} ===")
            else:
                state.status = "FAILED"
                state.error_message = "Publish failed."

        except Exception as e:
            logger.error(f"[Orchestrator] Pipeline failed at state {state.status}. Error: {e}")
            state.status = "FAILED"
            state.error_message = str(e)

        return state
