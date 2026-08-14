import os
import asyncio
import httpx
from src.core.interfaces import IVoiceEngine
from src.core.config import PipelineConfig

class VoiceEngine(IVoiceEngine):
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.mode = config.get("pipeline.mode", "mock")

    async def generate_voiceover(self, text: str, output_path: str) -> str:
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        if self.mode == "live":
            # ElevenLabs TTS API integration with custom voice configurations
            voice_id = self.config.get("apis.elevenlabs.voice_id")
            api_key = self.config.get("apis.elevenlabs.key")
            if not api_key:
                raise ValueError("ElevenLabs API key is missing.")

            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
            headers = {
                "xi-api-key": api_key,
                "Content-Type": "application/json",
                "accept": "audio/mpeg"
            }
            payload = {
                "text": text,
                "model_id": self.config.get("apis.elevenlabs.model_id", "eleven_monolingual_v1"),
                "voice_settings": {
                    "stability": 0.75,
                    "similarity_boost": 0.85
                }
            }

            async with httpx.AsyncClient() as client:
                res = await client.post(url, json=payload, headers=headers)
                res.raise_for_status()
                with open(output_path, "wb") as f:
                    f.write(res.content)
                return output_path
        else:
            # Mock Voice: Generate a low-frequency pink noise background hum (room tone)
            import shutil
            ffmpeg_path = shutil.which("ffmpeg")
            
            if not ffmpeg_path:
                with open(output_path, "wb") as f:
                    f.write(b"MOCK_WAV_AUDIO_STREAM_BYTES")
                return output_path

            # Duration will be estimated based on word count (approx 130 words per minute / 2.1 words per second)
            word_count = len(text.split())
            estimated_duration = max(2.5, word_count / 2.2)

            # Generate pink noise low pass filtered for a pleasant ambient drone sound
            cmd = (
                f'ffmpeg -y -f lavfi -i "anoisesrc=d={estimated_duration}:c=pink:r=44100" '
                f'-af "lowpass=f=120,volume=0.3" "{output_path}"'
            )

            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                raise RuntimeError(f"FFmpeg error generating mock audio: {stderr.decode()}")

            return output_path
        
    def estimate_text_duration(self, text: str) -> float:
        """Helper to get expected audio length for timing alignment."""
        word_count = len(text.split())
        return max(2.5, word_count / 2.2)
