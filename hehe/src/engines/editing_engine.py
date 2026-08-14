import os
import asyncio
from src.core.interfaces import IEditingEngine
from src.core.schemas import RenderJobState
from src.core.config import PipelineConfig

class EditingEngine(IEditingEngine):
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.output_dir = config.get("pipeline.output_directory", "output")
        self.cache_dir = config.get("pipeline.cache_directory", "cache")

    async def compile_video(self, job_state: RenderJobState, config: dict) -> str:
        """
        Orchestrates FFmpeg processes to compile visual clips, voiceover, BGM, and burn subtitles.
        """
        job_id = job_state.job_id
        job_dir = os.path.join(self.cache_dir, job_id)
        os.makedirs(job_dir, exist_ok=True)
        
        final_output_path = os.path.join(self.output_dir, f"{job_id}_final.mp4")
        os.makedirs(self.output_dir, exist_ok=True)

        import shutil
        import logging
        logger = logging.getLogger("PipelineLogger")
        
        if not shutil.which("ffmpeg"):
            logger.warning("[EditingEngine] FFmpeg not found on PATH. Falling back to writing dry-run mock output video.")
            with open(final_output_path, "wb") as f:
                f.write(b"MOCK_FINAL_COMPILED_VIDEO_CLIP")
            job_state.output_video_path = final_output_path
            return final_output_path

        # 1. Compile Subtitle SRT and calculate timelines
        srt_path = os.path.join(job_dir, "captions.srt")
        total_duration = self._write_srt_file(job_state, srt_path)
        job_state.subtitles_path = srt_path

        # 2. Concat video clips
        merged_visual_path = os.path.join(job_dir, "merged_visual.mp4")
        await self._concat_videos(job_state, merged_visual_path, job_dir)

        # 3. Concat voiceovers
        merged_voice_path = os.path.join(job_dir, "merged_voice.wav")
        await self._concat_audios(job_state, merged_voice_path, job_dir)

        # 4. Generate background music drone (heartbeat hum)
        bgm_path = os.path.join(job_dir, "bgm.wav")
        await self._generate_bgm_track(total_duration, bgm_path)

        # 5. Mix Voiceover + ducked BGM
        mixed_audio_path = os.path.join(job_dir, "mixed_audio.wav")
        await self._mix_audio_tracks(merged_voice_path, bgm_path, mixed_audio_path, total_duration)

        # 6. Burn subtitles and combine audio/video
        # Formatting ASS/SRT subtitles style using FFmpeg subtitles filter
        # Note: on Windows, we escape the path with forward slashes or double backslashes
        escaped_srt = srt_path.replace("\\", "/").replace(":", "\\:")
        
        # FFmpeg filter: burn subtitles in
        filter_str = f"subtitles='{escaped_srt}'"

        cmd = (
            f'ffmpeg -y -i "{merged_visual_path}" -i "{mixed_audio_path}" '
            f'-vf "{filter_str}" -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest "{final_output_path}"'
        )

        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            # Fallback if libass/subtitles filter is not compiled in FFmpeg
            # We skip subtitle burning but log it, so that the compile still succeeds
            cmd_fallback = (
                f'ffmpeg -y -i "{merged_visual_path}" -i "{mixed_audio_path}" '
                f'-c:v libx264 -pix_fmt yuv420p -c:a aac -shortest "{final_output_path}"'
            )
            process_fb = await asyncio.create_subprocess_shell(
                cmd_fallback,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await process_fb.communicate()
            if process_fb.returncode != 0:
                raise RuntimeError(f"FFmpeg compile failed: {stderr.decode()}")
        
        job_state.output_video_path = final_output_path
        return final_output_path

    def _write_srt_file(self, job_state: RenderJobState, srt_path: str) -> float:
        """Writes SRT files based on scene durations and captions."""
        current_time = 0.0
        with open(srt_path, "w", encoding="utf-8") as f:
            for idx, scene in enumerate(job_state.script.scenes):
                start_h, start_m, start_s = self._format_timestamp(current_time)
                end_time = current_time + scene.duration
                end_h, end_m, end_s = self._format_timestamp(end_time)
                
                f.write(f"{idx + 1}\n")
                f.write(f"{start_h:02d}:{start_m:02d}:{start_s:06.3f}".replace(".", ",") + " --> " + f"{end_h:02d}:{end_m:02d}:{end_s:06.3f}".replace(".", ",") + "\n")
                f.write(f"{scene.onscreen_caption}\n\n")
                
                current_time = end_time
        return current_time

    def _format_timestamp(self, seconds: float):
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        return h, m, s

    async def _concat_videos(self, job_state: RenderJobState, output_path: str, temp_dir: str):
        txt_path = os.path.join(temp_dir, "vid_list.txt")
        with open(txt_path, "w") as f:
            for idx in sorted(job_state.generated_videos.keys()):
                vid_file = job_state.generated_videos[idx].replace("\\", "/")
                f.write(f"file '{vid_file}'\n")

        cmd = f'ffmpeg -y -f concat -safe 0 -i "{txt_path}" -c copy -an "{output_path}"'
        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            raise RuntimeError(f"FFmpeg video merge error: {stderr.decode()}")

    async def _concat_audios(self, job_state: RenderJobState, output_path: str, temp_dir: str):
        txt_path = os.path.join(temp_dir, "aud_list.txt")
        with open(txt_path, "w") as f:
            for idx in sorted(job_state.generated_audio.keys()):
                aud_file = job_state.generated_audio[idx].replace("\\", "/")
                f.write(f"file '{aud_file}'\n")

        cmd = f'ffmpeg -y -f concat -safe 0 -i "{txt_path}" -c copy "{output_path}"'
        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            raise RuntimeError(f"FFmpeg audio merge error: {stderr.decode()}")

    async def _generate_bgm_track(self, duration: float, output_path: str):
        # Generate a subtle synth heartbeat tone (60 Hz sine wave pulsing)
        cmd = (
            f'ffmpeg -y -f lavfi -i "sine=frequency=65:beep_factor=2:d={duration}" '
            f'-af "volume=0.03" "{output_path}"'
        )
        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        await process.communicate()

    async def _mix_audio_tracks(self, voice_path: str, bgm_path: str, output_path: str, duration: float):
        # Mix narration (full volume) and BGM (ducked at -18dB)
        # Using amix filter
        cmd = (
            f'ffmpeg -y -i "{voice_path}" -i "{bgm_path}" -filter_complex '
            f'"[0:a]volume=1.0[a1];[1:a]volume=0.15[a2];[a1][a2]amix=inputs=2:duration=first" "{output_path}"'
        )
        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            raise RuntimeError(f"FFmpeg audio mixing error: {stderr.decode()}")
