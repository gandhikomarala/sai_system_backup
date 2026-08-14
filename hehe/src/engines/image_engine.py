import os
import asyncio
import httpx
from src.core.interfaces import IImageEngine
from src.core.config import PipelineConfig

class ImageEngine(IImageEngine):
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.mode = config.get("pipeline.mode", "mock")

    async def generate_image(self, prompt: str, seed: int, negative_prompt: str, output_path: str) -> str:
        # Create output directories if needed
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        if self.mode == "live":
            # Leonardo AI standard image generation request template
            api_key = self.config.get("apis.leonardo.key")
            if not api_key:
                raise ValueError("Leonardo API key is missing.")
            
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            payload = {
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "modelId": self.config.get("apis.leonardo.model_id"),
                "width": 1080,
                "height": 1920,
                "sd_version": "SDXL_0_9",
                "num_images": 1,
                "seed": seed
            }
            
            async with httpx.AsyncClient() as client:
                # 1. Post generation job
                res = await client.post("https://cloud.leonardo.ai/api/rest/v1/generations", json=payload, headers=headers)
                res.raise_for_status()
                gen_id = res.json()["sdGenerationJob"]["generationId"]
                
                # 2. Poll for results
                for _ in range(30):
                    await asyncio.sleep(2.0)
                    poll_res = await client.get(f"https://cloud.leonardo.ai/api/rest/v1/generations/{gen_id}", headers=headers)
                    poll_res.raise_for_status()
                    job_data = poll_res.json()["generations_by_pk"]
                    if job_data["status"] == "COMPLETE":
                        image_url = job_data["generated_images"][0]["url"]
                        # Download image file
                        img_res = await client.get(image_url)
                        img_res.raise_for_status()
                        with open(output_path, "wb") as f:
                            f.write(img_res.content)
                        return output_path
                raise TimeoutError("Leonardo.ai image generation timed out.")
        else:
            # Mock image generator using FFmpeg to create a solid colored plate
            import shutil
            ffmpeg_path = shutil.which("ffmpeg")
            
            if not ffmpeg_path:
                # Graceful degradation: write a tiny valid 1x1 black pixel PNG in pure Python
                # or a simple placeholder file to keep the workflow moving.
                # A 1x1 black PNG:
                png_bytes = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc\x60\x60\x60\x00\x00\x00\x04\x00\x01\x27\xbf\xdf\xc1\x00\x00\x00\x00IEND\xaeB`\x82'
                with open(output_path, "wb") as f:
                    f.write(png_bytes)
                return output_path

            # Resolve color based on prompts
            color_hex = "0x1a2b3c" # Default dark steel blue
            if "moss" in prompt.lower() or "emerald" in prompt.lower():
                color_hex = "0x0b2c15" # Emerald Green
            elif "gas" in prompt.lower() or "toxic" in prompt.lower():
                color_hex = "0x163a0a" # Toxic Green
            elif "fire" in prompt.lower() or "crumbling" in prompt.lower():
                color_hex = "0x401405" # Flame Orange-Red
            elif "hangs" in prompt.lower() or "moonlight" in prompt.lower():
                color_hex = "0x0a1a36" # Moonlit dark blue
            elif "amber heart" in prompt.lower() or "floating" in prompt.lower():
                color_hex = "0x4a3605" # Bright Amber Gold
            elif "crystal" in prompt.lower() or "holding" in prompt.lower():
                color_hex = "0x361605" # Mahogany gold
            elif "logo" in prompt.lower() or "compass" in prompt.lower():
                color_hex = "0x0f0f0f" # Dark grey-black

            # Run FFmpeg command to output a single frame image
            cmd = f'ffmpeg -y -f lavfi -i "color=color={color_hex}:size=1080x1920:duration=1" -vframes 1 "{output_path}"'
            
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise RuntimeError(f"FFmpeg error generating mock image: {stderr.decode()}")
                
            return output_path
