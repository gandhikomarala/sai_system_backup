# System Architecture & Technical Specifications
## Industrial-Grade AI-Powered Short Video Generation System

This document serves as the blueprints, architectural specifications, and implementation guidelines for building a commercial-ready, scalable vertical short video generation pipeline.

---

## 1. Complete System Architecture

To achieve high reliability, horizontal scalability, and ease of maintenance, the system is designed using a **Clean Architecture** model, decoupling external service integrations from the core business logic. 

```
                                 ┌─────────────────────────────────┐
                                 │       Client/CLI/Uploader       │
                                 └────────────────┬────────────────┘
                                                  │
                                 ┌────────────────▼────────────────┐
                                 │     Orchestrator Service        │
                                 └────────────────┬────────────────┘
                                                  │
                  ┌───────────────────────────────┼───────────────────────────────┐
                  ▼                               ▼                               ▼
    ┌───────────────────────────┐   ┌───────────────────────────┐   ┌───────────────────────────┐
    │       StoryEngine         │   │       PromptEngine        │   │        ImageEngine        │
    │   (LLM / JSON Parser)     │   │   (Style & Context)       │   │ (SDXL/Midjourney/Leonardo)│
    └─────────────┬─────────────┘   └─────────────┬─────────────┘   └─────────────┬─────────────┘
                  │                               │                               │
                  └───────────────────────────────┼───────────────────────────────┘
                                                  │ (Domain Interfaces)
                  ┌───────────────────────────────┼───────────────────────────────┐
                  ▼                               ▼                               ▼
    ┌───────────────────────────┐   ┌───────────────────────────┐   ┌───────────────────────────┐
    │        VideoEngine        │   │        VoiceEngine        │   │       EditingEngine       │
    │   (Runway/Kling/Luma)     │   │  (ElevenLabs/OpenAI Audio)│   │     (FFmpeg/MoviePy)      │
    └───────────────────────────┘   └───────────────────────────┘   └───────────────────────────┘
```

### Architectural Principles Applied:
1. **SOLID Principles**:
   - **Single Responsibility (SRP)**: Each engine is responsible for exactly one stage of the pipeline (e.g., `VoiceEngine` only generates and cleans audio).
   - **Open/Closed (OCP)**: New engines can be added by implementing core interfaces without modifying the orchestrator.
   - **Liskov Substitution (LSP)**: Any subclass implementing `IImageEngine` can be swapped dynamically.
   - **Interface Segregation (ISP)**: Clients interact with highly focused interfaces rather than generic, bloated service classes.
   - **Dependency Inversion (DIP)**: High-level orchestrators depend on abstract interfaces, not concrete API implementations.
2. **State Machine State Management**: The generation process uses a database state manager to persist progress (e.g., `state: SCRIPT_GENERATED`, `state: IMAGES_RENDERED`). This allows for task retries, human-in-the-loop checkpoints, and job recovery.

---

## 2. Folder Structure

The folder structure below is organized to isolate domain representations, implementations, utility functions, and deployment configurations.

```
hehe/
├── config/
│   ├── pipeline_config.yaml      # Master config: resolutions, frames-per-second, styles, API keys
│   └── templates/
│       ├── story_prompt.txt      # Instructs LLM to generate hook-problem-climax script
│       ├── prompt_opt.txt        # Prompts for scene styling consistency
│       └── subtitle_style.json   # FFmpeg SSA/ASS subtitle styling rules
├── src/
│   ├── main.py                   # System CLI entrypoint and orchestrator daemon
│   ├── core/
│   │   ├── __init__.py
│   │   ├── interfaces.py         # Abstract Base Classes (ABCs) for all engines
│   │   ├── schemas.py            # Pydantic schemas (Scene, Script, JobState)
│   │   └── config.py             # YAML loader and environment variable validator
│   ├── engines/
│   │   ├── __init__.py
│   │   ├── story_engine.py       # Interacts with Gemini/Claude to produce structured script
│   │   ├── prompt_engine.py      # Combines characters, actions, and environments into detailed descriptions
│   │   ├── image_engine.py       # Dispatches requests to Leonardo or Replicate/SDXL
│   │   ├── video_engine.py       # Interfaces with Kling / RunwayML REST endpoints
│   │   ├── voice_engine.py       # Dispatches text to ElevenLabs and formats output (Strategic pauses)
│   │   ├── editing_engine.py     # Assembles raw audio, video, transitions, and burns subtitles using FFmpeg
│   │   └── uploader_engine.py    # Integrates with YouTube API, TikTok Graph, Instagram Graph
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── orchestrator.py       # Coordinate-agent driving the state machine loop
│   │   └── pipeline_agents.py    # Declarative definitions of Agent 1 to 12
│   └── utils/
│       ├── __init__.py
│       ├── ffmpeg_helper.py      # Build-time FFmpeg command constructors
│       └── validators.py         # Subtitle timing and aspect-ratio validation rules
├── tests/
│   ├── __init__.py
│   ├── test_engines.py           # Verification of mock/live integrations
│   └── test_video.py             # Rendering validation tests
├── docs/
│   └── system_architecture.md    # Local documentation
├── requirements.txt              # Production dependencies
└── README.md                     # Installation guide
```

---

## 3. Agent Workflow (12-Agent System)

The system delegates responsibilities to 12 specialized agents, communicating via a centralized state schema:

```
[Agent 1: Story Selector]
        │ (Topic / Trend Hook)
        ▼
[Agent 2: Script Writer] 
        │ (7-Scene Script JSON)
        ▼
[Agent 3: Storyboard Generator]
        │ (Camera Angles, Lightings, Action desc)
        ▼
[Agent 4: Prompt Optimizer]
        │ (Expanded SDXL/Midjourney prompts)
        ▼
[Agent 5: Image Generator]
        │ (Scene Base Images)
        ▼
[Agent 6: Consistency Checker]
        │ (Identity Validation / Face Swap)
        ▼
[Agent 7: Video Generator]
        │ (8s Generated MP4 clips)
        ▼
[Agent 8: Voice Generator]
        │ (Narrator WAV + Timestamps)
        ▼
[Agent 9: Subtitle Generator]
        │ (Stylized ASS Subtitles)
        ▼
[Agent 10: Video Editor (FFmpeg)]
        │ (Assembled Final Reel MP4)
        ▼
[Agent 11: Quality Reviewer]
        │ (Duration, Aspect, Continuity Checks)
        ▼
[Agent 12: Uploader] -> [YouTube Shorts / Reels / TikTok]
```

### Agent Configuration Details:
* **Agent 1: Story Selector**: Extracts viral trends or matches incoming long-form articles to construct high-retention stories.
* **Agent 2: Script Writer**: Structured output parser breaking the story into 7 high-impact parts.
* **Agent 3: Storyboard Generator**: Configures framing, colors, camera movements, and environmental factors.
* **Agent 4: Prompt Optimizer**: Incorporates character reference descriptions, negative prompts, and lighting cues.
* **Agent 5: Image Generator**: Async worker pool sending requests to the chosen API, maintaining seed ranges.
* **Agent 6: Consistency Checker**: Runs facial similarity scoring (using ArcFace or InsightFace). If drift exceeds 20%, flags for regeneration or performs face-swap correction.
* **Agent 7: Video Generator**: Dispatches seed images to video models (Runway Gen-3 / Kling) using detailed camera motion prompts.
* **Agent 8: Voice Generator**: Generates TTS, injecting `<break time="X.Xs"/>` tags to control pacing.
* **Agent 9: Subtitle Generator**: Extracts word-level timestamps using Whisper and formats them into kinetic subtitles.
* **Agent 10: Video Editor (FFmpeg)**: Orchestrates transitions, zooms, background music (ducked at -18dB during voiceover), and SFX layers.
* **Agent 11: Quality Reviewer**: Validates output audio synchronization, video resolutions, frame rates, and black-frame boundaries.
* **Agent 12: Uploader**: Publishes automatically using OAuth tokens.

---

## 4. Prompt Templates

To enforce JSON outputs and high cinematic quality, these system prompts are injected into the LLM context.

### Template 4.1: Script & Storyboard Generator (LLM)
```markdown
You are a viral short video scriptwriter and director.
Your goal is to parse a raw story into a high-retention 60-second video split into EXACTLY 7 structured scenes:
1. Hook (0-3s) - Captures instant attention
2. Problem (3-12s) - Establishes the primary conflict
3. Conflict (12-25s) - Escalates the struggle
4. Emotion (25-38s) - Deepens emotional connection
5. Climax (38-48s) - Peak dramatic moment
6. Ending (48-55s) - Resolution of the conflict
7. Call to Action (55-60s) - Drives user engagement (Subscribe/Share)

Your output MUST be a valid JSON object matching this schema:
{
  "project_title": "string",
  "style_profile": {
    "art_style": "Cinematic, dark fantasy, highly detailed, photorealistic",
    "color_palette": "Moody amber and steel blue",
    "lighting": "Low-key, volumetric fog, dramatic rim lighting",
    "lens": "85mm anamorphic lens, shallow depth of field"
  },
  "scenes": [
    {
      "scene_number": 1,
      "duration": 5.0,
      "visual_description": "A close-up of a tired detective examining a glowing blue crystal in his dimly lit study.",
      "camera_angle": "Macro close-up, panning up",
      "lighting": "Volumetric neon light reflecting off wet glass",
      "character_emotion": "Intense curiosity mixed with fatigue",
      "facial_expression": "Furrowed brow, squinted eyes, slight grit of teeth",
      "body_language": "Leaning forward, hands trembling slightly",
      "voiceover_script": "They said this artifact was lost. But here it is, breathing in my hands.",
      "onscreen_caption": "It was never lost...",
      "sound_effects": "Low hum of crystal, rain hitting window pane",
      "transition": "Fade black"
    }
    // ... 6 more scenes ...
  ]
}
```

### Template 4.2: Prompt Expansion Optimizer (Agent 4)
```markdown
Given the scene description, character description, and style profile, generate a highly detailed image generation prompt.
Use the following strict structure:
[Core Subject Action/Expression], [Camera Shot Type & Framing], [Lens Type & Aperture], [Lighting Configuration], [Environment Details], [Color Grading & Art Style], [Negative Prompt Qualifiers]

Input Character: "Leo: 35-year-old explorer, scarred right cheek, dark leather coat, amber eyes, short brown stubble hair."
Input Scene: Leo stands at the entrance of a forgotten golden temple. He is amazed.
Output Prompt:
"Leo, a 35-year-old explorer with a scarred right cheek, short brown stubble hair, wearing a dark leather coat, amber eyes, staring upward with wide-eyed amazement and parted lips. Medium wide shot, high-angle looking down, shot on 35mm anamorphic lens, golden hour rim lighting, forgotten stone temple covered in overgrown vines, dust particles floating in light shafts, cinematic color grading, teal and orange palette. --ar 9:16 --seed 42069"
```

---

## 5. Scene Generation Logic

Each story is mathematically mapped into a high-impact timeline:
* **Hook (0-3 sec)**: High-speed camera pan, shocking visual. Voiceover starts at 0.1s. Captions: bold, yellow, large.
* **Problem (3-12 sec)**: Medium shot, low-key lighting, establishing characters.
* **Conflict (12-25 sec)**: High-contrast coloring, quick cuts (zoom in), intense sound effects.
* **Emotion (25-38 sec)**: Extreme close-up on character's eyes/expression. Slow camera drift.
* **Climax (38-48 sec)**: Epic wide shot, high kinetic motion, volumetric particles.
* **Ending (48-55 sec)**: High contrast to Hook. Light, resolved palette.
* **CTA (55-60s)**: High-contrast screen, animated arrow or subscriber icon on overlay.

---

## 6. Character Consistency Strategy

The pipeline implements a three-tier defense against character identity drift (face/clothes/style shifting):

1. **Structured Seed-locking**: We generate a character sheet (multiple poses of Leo) first. We extract a high-quality reference face image and store it in the project path as `reference_face.png`.
2. **Dynamic CREF & SREF Parameters**:
   - If using Midjourney API (via wrappers like GoApi/ImagineAPI): append `--cref [reference_face_url] --cw 80 --sref [style_reference_url]`.
   - If using Stable Diffusion / Leonardo API: Use IP-Adapter (Image Prompt Adapter) with `reference_face.png` set to strength `0.75` and use the same noise seed.
3. **Face Swapping Corrective Loop**:
   - For every generated scene frame, we run an automated post-process step:
     ```python
     similarity = face_verifier.verify(generated_image, reference_face)
     if similarity < 0.70:
         # Apply insightface/reactor script to overlay original face back onto frame
         generated_image = face_swapper.swap(generated_image, reference_face)
     ```

---

## 7. AI Tool Comparison Table

| Tool Category | Options Evaluated | REST API Support | Character Consistency Quality | Pricing Model | Chosen Option & Rationale |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **LLM Orchestration** | ChatGPT-4o, Claude 3.5 Sonnet, Gemini 1.5 Pro | Yes (OpenAI, Anthropic, Google Cloud) | N/A | Pay-as-you-go / Token | **Gemini 1.5 Pro**: Offers massive 2M token context window, native support for structured JSON schema outputs, and excellent pricing per token. |
| **Image Generation** | Midjourney, Leonardo.ai, Adobe Firefly, SDXL (Replicate) | Leonardo/Replicate: Native. Midjourney: Unofficial. | Midjourney: High (cref). Leonardo: Medium. SDXL: High (IP-Adapter). | Subscription / Credit based | **Leonardo.ai API**: Official developer API, excellent pre-trained cinematic styles, and native support for character reference / seed locking parameters. |
| **Video Generation** | Runway Gen-3, Luma Dream Machine, Kling AI, Pika, Hailuo | Runway/Kling: Yes. Luma: Yes. | Luma: Medium. Kling: High. Runway: High. | Credits / API subscription | **Kling AI / Luma API**: Outstanding motion prompt adherence, high-resolution output, official developer endpoints, and cost-effective pricing compared to Runway. |
| **Voice Over** | ElevenLabs, OpenAI Audio, Edge-TTS | Yes | N/A | Subscription / Character based | **ElevenLabs**: Unmatched emotional inflection, custom voice cloning, and direct support for timestamp alignments. |
| **Video Compilation** | CapCut SDK, DaVinci API, FFmpeg, MoviePy | FFmpeg/MoviePy: Open Source. | N/A | Free (Open Source) | **FFmpeg + MoviePy**: MoviePy is used for timeline arrangement, and FFmpeg is used directly via subprocess for fast rendering, filters, transitions, and audio ducking. |

---

## 8. Automation & Publishing Workflow

The system runs asynchronously using a task broker architecture to handle API rate limits and rendering times.

1. **Triggering**: A new topic request enters via a FastAPI endpoint.
2. **Worker Scheduling**: A Celery/RabbitMQ task is dispatched. The task downloads configurations and assigns a unique `job_id`.
3. **Chunked Generation**: All 7 scene image generations and audio generations run in parallel using python `asyncio.gather`.
4. **Rendering**: Once all assets are downloaded, they are assembled into clips. The final render is exported to a local `/output/` folder and uploaded to AWS S3.
5. **Publishing**: Scheduled cron jobs check ready uploads and publish them during high-traffic hours.

---

## 9. Cost Analysis (Per 60s Reel)

Below is the calculated cost breakdown per video generation using live commercial developer pricing:

| Service Stage | API Provider | Metric | Cost Unit Rate | Cost per Short |
| :--- | :--- | :--- | :--- | :--- |
| **Script/Storyboard** | Gemini 1.5 Pro | 5,000 Input tokens / 2,000 Output tokens | $0.00125/1K in, $0.005/1K out | **$0.016** |
| **Image Gen (7 scenes)** | Leonardo.ai API | 7 images (cinematic preset, IP-adapter) | $0.012 per generation | **$0.084** |
| **Video Gen (7 scenes)** | Kling AI API | 7 clips (4s each, interpolated to 8s) | $0.15 per video generation | **$1.050** |
| **Voice narration (75s)** | ElevenLabs | ~900 characters | $0.15 / 1000 characters | **$0.135** |
| **Transcription/Subtitles** | OpenAI Whisper | ~1 minute of audio | $0.006 / minute | **$0.006** |
| **Rendering & Compute** | AWS EC2 (g4dn.xlarge) | ~2 minutes execution time | $0.526 / hour | **$0.018** |
| **Total Production Cost** | | | | **$1.309** |

---

## 10. Future Scaling Strategy & VC Talking Points

### Technical Scaling Upgrades
* **Dynamic GPU Autoscale**: Move the FFmpeg rendering tasks into serverless GPU clusters (e.g., RunPod or Modal) so that rendering 100 videos concurrently completes in under 2 minutes.
* **Distributed Image Cache**: Implement hash-checking on storyboard visuals to avoid generating identical images for recurrent scenery.
* **Self-Improving Prompt Loop**: Tie publishing metrics back to the Story Selector DB. Train a custom reinforcement learning model to prompt the story selector based on what topics are trending.
