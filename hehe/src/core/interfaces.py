from abc import ABC, abstractmethod
from src.core.schemas import Script, RenderJobState
from typing import List, Dict

class IStoryEngine(ABC):
    @abstractmethod
    async def generate_script(self, story_input: str) -> Script:
        """Parses a raw story/text input into a structured 7-scene Script."""
        pass

class IPromptEngine(ABC):
    @abstractmethod
    def optimize_prompts(self, script: Script, character_reference: str) -> Script:
        """Enforces uniform prompts, appending character reference details to maintain visual identity."""
        pass

class IImageEngine(ABC):
    @abstractmethod
    async def generate_image(self, prompt: str, seed: int, negative_prompt: str, output_path: str) -> str:
        """Invokes the image API (Leonardo/SDXL) to render a scene base frame."""
        pass

class IVideoEngine(ABC):
    @abstractmethod
    async def animate_image(self, image_path: str, motion_prompt: str, duration: float, output_path: str) -> str:
        """Invokes the video API (Runway/Kling) to animate the static base frame."""
        pass

class IVoiceEngine(ABC):
    @abstractmethod
    async def generate_voiceover(self, text: str, output_path: str) -> str:
        """Invokes the TTS API (ElevenLabs) to output vocal narration with timestamps."""
        pass

class IEditingEngine(ABC):
    @abstractmethod
    async def compile_video(self, job_state: RenderJobState, config: dict) -> str:
        """Merges video clips, narration, sound effects, subtitles, and background music into a final short."""
        pass

class IUploaderEngine(ABC):
    @abstractmethod
    async def publish_video(self, video_path: str, title: str, metadata: dict) -> bool:
        """Publishes the finalized render to media platforms (YT, Reels, TikTok)."""
        pass
