# Industrial-Grade AI Short Video Generation Pipeline

An end-to-end modular pipeline that automatically converts raw stories into structured vertical short videos (9:16) optimized for YouTube Shorts, Instagram Reels, and TikTok.

---

## Features
- **12-Agent System Architecture**: Segmented agents coordinating story selection, visual scriptwriting, prompt engineering, asset generation, QC, and publishing.
- **SOLID Clean Design**: Implement abstract engines that decouple specific generative APIs from the core rendering flow. Swap ElevenLabs, Leonardo.ai, or Kling by updating configs.
- **Automated QC Gates**: Checks aspect ratios, frame rates, audio sync, and face consistency scores.
- **Dynamic Camera Bobbing**: In local mock rendering mode, static base image frames are scaled and bobbed vertical-sinusoidally using FFmpeg to simulate handheld panning.
- **Mock & Live Modes**: Test the entire compilation logic without running up real API costs.

---

## Installation & Prerequisites

1. **System Dependency**: Make sure **FFmpeg** and **FFprobe** are installed on your system and added to your environment `PATH` variables.
2. **Python Setup**:
   ```bash
   pip install -r requirements.txt
   ```

---

## Execution

### Run in Mock Mode (Default)
Builds and renders a full 60-second video with animated colored scenes matching the story, synthesizes pink-noise voice narration layers, overlaying subtitles, and ducks background hums.
```bash
python -m src.main --mode mock
```

### Run in Live API Mode
Configure your credentials in `config/pipeline_config.yaml` or pass them in environment variables, then execute:
```bash
python -m src.main --mode live --story "A mysterious warrior walks through a snowy mountain path and finds a sword."
```

---

## Directory Structure
- `config/`: Contains YAML config parameters.
- `src/core/`: Contains schemas and engine interfaces (SOLID).
- `src/engines/`: Houses concrete API integration engines.
- `src/agents/`: Multi-agent coordinator state machines.
- `src/utils/`: Quality validators and asset builders.
- `docs/`: Holds architectural diagrams and documentation.
