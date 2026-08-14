from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any

class StyleProfile(BaseModel):
    art_style: str = Field(..., description="E.g., Cinematic, photorealistic, 3D render")
    color_palette: str = Field(..., description="E.g., Moody amber and steel blue")
    lighting: str = Field(..., description="E.g., Low-key, volumetric shafts of light")
    lens: str = Field(..., description="E.g., 85mm anamorphic lens, shallow depth of field")

class Scene(BaseModel):
    scene_number: int = Field(..., description="Chronological sequence number of the scene (1 to 7)")
    duration: float = Field(..., description="Scene duration in seconds (typically 5 to 10 seconds)")
    visual_description: str = Field(..., description="Action occurring in the scene")
    camera_angle: str = Field(..., description="Camera movement and framing, e.g., Extreme Close-up, pan left")
    lighting: str = Field(..., description="Scenic lighting description")
    color_palette: str = Field(..., description="Color grading details")
    lens_type: str = Field(..., description="Lens specifications")
    character_emotion: str = Field(..., description="Emotion of the focal character")
    facial_expression: str = Field(..., description="Detailed facial expression cues")
    body_language: str = Field(..., description="Posture and physical gestures")
    voiceover_script: str = Field(..., description="Narration spoken during this scene")
    onscreen_caption: str = Field(..., description="Viral kinetic text to display on screen")
    image_prompt: str = Field(..., description="High-detail prompt for image generation models")
    animation_prompt: str = Field(..., description="Detailed instructions for camera movement/object interpolation")
    sound_effects: str = Field(..., description="SFX cues to render")
    transition: str = Field(..., description="Visual transition, e.g., Fade, Cut, Zoom, Cross-dissolve")

class Script(BaseModel):
    project_title: str = Field(..., description="The name of the reel or project")
    style_profile: StyleProfile
    scenes: List[Scene] = Field(..., description="Exactly 7 chronological scenes representing the story structure")

class Character(BaseModel):
    name: str
    description: str
    face_reference: Optional[str] = None

class RenderJobState(BaseModel):
    job_id: str
    status: str  # 'PENDING', 'GENERATING_ASSETS', 'EDITING', 'COMPLETED', 'FAILED'
    script: Optional[Script] = None
    generated_images: Dict[int, str] = {}  # scene_number -> image_path
    generated_videos: Dict[int, str] = {}  # scene_number -> video_path
    generated_audio: Dict[int, str] = {}   # scene_number -> audio_path
    subtitles_path: Optional[str] = None
    output_video_path: Optional[str] = None
    error_message: Optional[str] = None
