from src.core.interfaces import IPromptEngine
from src.core.schemas import Script
from src.core.config import PipelineConfig

class PromptEngine(IPromptEngine):
    def __init__(self, config: PipelineConfig):
        self.config = config

    def optimize_prompts(self, script: Script, character_reference: str) -> Script:
        """
        Walks through each scene in the script and optimizes the image_prompt
        by combining: character specifications, scene visual description, camera placement,
        lighting specs, color grading, and lens profiles from the global style profile.
        """
        optimized_scenes = []
        style = script.style_profile

        for scene in script.scenes:
            # Skip graphics or non-character screens (like CTA screen 7)
            if "logo" in scene.visual_description.lower() or "subscribe" in scene.onscreen_caption.lower():
                optimized_scenes.append(scene)
                continue

            # Core components of a cinematic prompt
            subject = f"{character_reference}, facial expression: {scene.facial_expression}, emotion: {scene.character_emotion}, body language: {scene.body_language}"
            framing = f"{scene.camera_angle}, lens: {scene.lens_type or style.lens}"
            lighting = f"{scene.lighting}, color grading: {scene.color_palette or style.color_palette}"
            environment = f"environment: {scene.visual_description}"
            art_style = f"style: {style.art_style}"

            # Join elements into a single clean prompt structure
            optimized_prompt = f"{subject}. {framing}. {lighting}. {environment}. {art_style}. --ar 9:16 --seed 2026"
            
            # Create a copy with the optimized prompt
            updated_scene = scene.model_copy(update={"image_prompt": optimized_prompt})
            optimized_scenes.append(updated_scene)

        # Return updated script
        return script.model_copy(update={"scenes": optimized_scenes})
