import json
import httpx
from src.core.interfaces import IStoryEngine
from src.core.schemas import Script, Scene, StyleProfile
from src.core.config import PipelineConfig

class StoryEngine(IStoryEngine):
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.mode = config.get("pipeline.mode", "mock")

    async def generate_script(self, story_input: str) -> Script:
        if self.mode == "live":
            # Real API call implementation skeleton
            api_key = self.config.get("apis.openai.key")
            if not api_key:
                raise ValueError("API key for OpenAI is missing in configuration.")
            
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": self.config.get("apis.openai.model", "gpt-4o"),
                "messages": [
                    {"role": "system", "content": "You are a professional storyboard writer. Output ONLY a valid JSON Script matching the schema."},
                    {"role": "user", "content": f"Convert the following story into exactly 7 cinematic scenes:\n{story_input}"}
                ],
                "response_format": {"type": "json_object"}
            }
            
            async with httpx.AsyncClient() as client:
                res = await client.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers, timeout=30.0)
                res.raise_for_status()
                data = res.json()
                content = data["choices"][0]["message"]["content"]
                return Script.model_validate_json(content)
        else:
            # High-fidelity mock screenplay about Explorer Leo
            return Script(
                project_title="Leo and the Forgotten Temple",
                style_profile=StyleProfile(
                    art_style="Cinematic, detailed photorealism, gritty adventure",
                    color_palette="Warm gold highlights, rich dark amber, shadow-filled backgrounds",
                    lighting="Low-key golden hour shafts, volumetric dust particles, heavy rim lighting",
                    lens="85mm anamorphic, shallow depth of field"
                ),
                scenes=[
                    Scene(
                        scene_number=1,
                        duration=3.0,
                        visual_description="Leo stands in front of a giant moss-covered stone portal. Dust rises as he brushes the runes.",
                        camera_angle="Low-angle close-up, panning upward",
                        lighting="Volumetric golden rays breaking through canopy",
                        color_palette="Emerald green moss and deep golden rays",
                        lens_type="50mm prime, f/1.8",
                        character_emotion="Awe and focus",
                        facial_expression="Slightly parted lips, intense gaze, focused brow",
                        body_language="Standing firm, reaching hand toward stone runes",
                        voiceover_script="They told me this temple was a myth. But the stones never lie.",
                        onscreen_caption="THE PORTAL IS REAL",
                        image_prompt="A close-up shot of Leo, 35-year-old explorer, scarred right cheek, dark leather coat, amber eyes, short stubble. Brushing moss from ancient temple runes. Volumetric light shafts.",
                        animation_prompt="Slow push-in towards Leo's hand as runes begin to glow, particles floating in air.",
                        sound_effects="Heavy rumble of stone, wind whispering through trees",
                        transition="Fade black"
                    ),
                    Scene(
                        scene_number=2,
                        duration=8.0,
                        visual_description="Leo steps into the dark corridor. A sudden hiss echoes, and green gas vents from the walls.",
                        camera_angle="Medium wide tracking shot behind Leo",
                        lighting="Deep shadows with neon green bioluminescent gas glows",
                        color_palette="Toxic greens contrasting dark brown leather jacket",
                        lens_type="35mm anamorphic, deep focus",
                        character_emotion="Alarm and caution",
                        facial_expression="Eyes widened, mouth pulled tight, tensed nostrils",
                        body_language="Leaning back, shielding face with his leather sleeve",
                        voiceover_script="A trap! The ancient guardians are still awake.",
                        onscreen_caption="TRAP ACTIVATED",
                        image_prompt="Leo, 35-year-old explorer, scarred right cheek, leather coat, coughing and covering his mouth as bright green gas fills a dark stone hallway. Moody lighting.",
                        animation_prompt="Swirling volumetric gas particles moving rapidly, camera shaking slightly.",
                        sound_effects="Hissing gas, heart beating rapidly",
                        transition="Whip pan right"
                    ),
                    Scene(
                        scene_number=3,
                        duration=12.0,
                        visual_description="Leo runs through the cracking floor corridor as stone slabs collapse into a bottomless pit.",
                        camera_angle="Dynamic front track running shot",
                        lighting="Flashing red flame pillars from below",
                        color_palette="Warm fire glow, silhouette contrast",
                        lens_type="24mm wide angle, motion-blurred edges",
                        character_emotion="Desperation, adrenaline",
                        facial_expression="Gritted teeth, sweat beads, eyes locked forward",
                        body_language="Full sprint, arms pumping, coat flying back",
                        voiceover_script="No turning back now. It's either the prize, or the abyss.",
                        onscreen_caption="NO ESCAPE",
                        image_prompt="Action shot of Leo, 35-year-old explorer, scarred right cheek, sprinting down a crumbling stone corridor, fire glowing from beneath the collapsing tiles. Cinematic action.",
                        animation_prompt="Debris falling down, background fire flickering, high-speed camera motion blur.",
                        sound_effects="Crashing stone slabs, roaring flames",
                        transition="Cut"
                    ),
                    Scene(
                        scene_number=4,
                        duration=12.0,
                        visual_description="Leo hangs by one hand on a broken ledge. He looks down at the endless pit, breathing heavily.",
                        camera_angle="High angle looking down over Leo's face",
                        lighting="Faint blue moonlight from the ceiling dome",
                        color_palette="Cold blues, stark pale highlights on skin",
                        lens_type="85mm close-up, high detail",
                        character_emotion="Exhaustion, near-defeat",
                        facial_expression="Furrowed brow, sweat dripping, heavy gasping mouth",
                        body_language="Dangling arm tensed, muscles straining, feet scratching wall",
                        voiceover_script="Is this where it ends? Just another explorer forgotten by time?",
                        onscreen_caption="AT THE EDGE",
                        image_prompt="Extreme close-up of Leo, 35-year-old explorer, scarred right cheek, sweat-covered face, looking up with desperation while hanging from a dark stone ledge. Pale blue moonlight.",
                        animation_prompt="Slow camera pan over Leo's face, micro-movements of sweat droplets sliding down.",
                        sound_effects="Deep echo of wind, rocks crumbling below",
                        transition="Slow dissolve"
                    ),
                    Scene(
                        scene_number=5,
                        duration=10.0,
                        visual_description="With a final roar, Leo pulls himself up and catches sight of the golden artifact floating on a pedestal.",
                        camera_angle="Low-angle wide shot revealing the treasure chamber",
                        lighting="Blinding golden light emanating from the pedestal",
                        color_palette="Intense golden-amber, high bloom",
                        lens_type="50mm prime, anamorphic flare",
                        character_emotion="Triumph, wonder",
                        facial_expression="Wide eyes reflecting gold light, mud-streaked smile",
                        body_language="Standing tall, shoulders back, hand reaching out toward the artifact",
                        voiceover_script="There it is... the Amber Heart. It's beautiful.",
                        onscreen_caption="THE AMBER HEART",
                        image_prompt="Leo, 35-year-old explorer, scarred right cheek, leather coat, standing inside a massive temple chamber looking at a glowing floating golden artifact. Blinding gold rays.",
                        animation_prompt="Volumetric golden particles swirling around the artifact, light flares reflecting on Leo's jacket.",
                        sound_effects="Angelic choral pad, magical chime",
                        transition="Flash zoom"
                    ),
                    Scene(
                        scene_number=6,
                        duration=7.0,
                        visual_description="Leo grasps the Amber Heart. The temple stops shaking and glows with tranquil golden lines.",
                        camera_angle="Medium close-up shot",
                        lighting="Soft golden glow illuminating his face",
                        color_palette="Warm gold and rich mahogany textures",
                        lens_type="85mm, shallow depth of field",
                        character_emotion="Peace, achievement",
                        facial_expression="Softened eyes, breathing slowing down, subtle smile of relief",
                        body_language="Holding the glowing golden crystal close to his chest with both hands",
                        voiceover_script="History is written by the survivors. And I am going home.",
                        onscreen_caption="SURVIVED",
                        image_prompt="Close up of Leo, 35-year-old explorer, scarred right cheek, holding a glowing golden crystal in his hands, soft lighting, peaceful expression.",
                        animation_prompt="Glow pulsating gently, dust particles settling down around Leo.",
                        sound_effects="Rumble fading out, soft ambient synth",
                        transition="Fade black"
                    ),
                    Scene(
                        scene_number=7,
                        duration=5.0,
                        visual_description="The screen fades to black with a pulsing golden logo and call to action text.",
                        camera_angle="Graphic overlay, no camera frame",
                        lighting="High contrast digital studio lighting",
                        color_palette="Gold and black",
                        lens_type="Digital graphic",
                        character_emotion="None",
                        facial_expression="None",
                        body_language="None",
                        voiceover_script="Want to see the next adventure? Hit subscribe now.",
                        onscreen_caption="SUBSCRIBE FOR MORE",
                        image_prompt="A dark backdrop with a glowing golden explorer compass logo, minimalist design, epic lighting.",
                        animation_prompt="Logo rotating slowly and glowing, text zooming in.",
                        sound_effects="Bass drop, click sound effect",
                        transition="Cut to end"
                    )
                ]
            )
