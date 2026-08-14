
# Bird Counting and Weight Estimation (Demo)

NOTE:
This demo uses a SYNTHETIC poultry CCTV-style video generated programmatically
to demonstrate detection, tracking, counting, and annotation.

## Methodology
- Detection: Simulated bird blobs (replace with YOLOv8)
- Tracking: Stable synthetic IDs (replace with ByteTrack)
- Counting: Unique track IDs per timestamp
- Weight Estimation: Pixel-area based weight index

## API
Endpoints:
- GET /health
- POST /analyze_video

## Output Artifacts
- outputs/annotated_video.mp4
- outputs/sample_response.json
