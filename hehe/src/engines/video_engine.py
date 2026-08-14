import os
import asyncio
import httpx
from src.core.interfaces import IVideoEngine
from src.core.config import PipelineConfig

class VideoEngine(IVideoEngine):
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.mode = config.get("pipeline.mode", "mock")

    async def animate_image(self, image_path: str, motion_prompt: str, duration: float, output_path: str) -> str:
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        if self.mode == "live":
            # Kling AI dynamic image-to-video API request template
            api_key = self.config.get("apis.kling.key")
            if not api_key:
                raise ValueError("Kling AI API key is missing.")
                
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "image": image_path,
                "prompt": motion_prompt,
                "duration": duration,
                "camera_movement": "zoom_in_slow",
                "aspect_ratio": "9:16"
            }
            
            async with httpx.AsyncClient() as client:
                res = await client.post("https://api.klingai.com/v1/videos/image-to-video", json=payload, headers=headers)
                res.raise_for_status()
                job_id = res.json()["job_id"]
                
                # Poll status
                for _ in range(60):
                    await asyncio.sleep(5.0)
                    status_res = await client.get(f"https://api.klingai.com/v1/videos/jobs/{job_id}", headers=headers)
                    status_res.raise_for_status()
                    job_data = status_res.json()
                    if job_data["status"] == "SUCCEEDED":
                        video_url = job_data["video_url"]
                        vid_download = await client.get(video_url)
                        vid_download.raise_for_status()
                        with open(output_path, "wb") as f:
                            f.write(vid_download.content)
                        return output_path
                raise TimeoutError("Kling AI image animation job timed out.")
        else:
            # Mock Video Generator: scale image and apply sinusoidal vertical pan (camera bobbing)
            import shutil
            ffmpeg_path = shutil.which("ffmpeg")
            
            if not ffmpeg_path:
                # Write a dummy mock mp4 file
                with open(output_path, "wb") as f:
                    f.write(b"MOCK_MP4_VIDEO_STREAM_BYTES")
                return output_path

            fps = self.config.get("render.fps", 30)
            
            # Subprocess execution using FFmpeg to output a moving visual clip
            cmd = (
                f'ffmpeg -y -loop 1 -i "{image_path}" '
                f'-vf "scale=1280:2276,crop=1080:1920:\'(in_w-out_w)/2\':\'(in_h-out_h)/2+80*sin(t*1.5)\'" '
                f'-c:v libx264 -t {duration} -r {fps} -pix_fmt yuv420p "{output_path}"'
            )
            
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise RuntimeError(f"FFmpeg error generating mock video: {stderr.decode()}")
                
            return output_path
