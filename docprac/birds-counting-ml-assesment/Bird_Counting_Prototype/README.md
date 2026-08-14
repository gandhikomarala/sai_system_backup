
# Bird Counting and Weight Estimation (CCTV)

## Setup
pip install -r requirements.txt

## Run API
uvicorn app.main:app --reload

## Example Call
curl -X POST http://127.0.0.1:8000/analyze_video -F "video=@sample.mp4"

## Methodology
- Detection: YOLO (pretrained)
- Tracking: ByteTrack
- Counting: Unique track IDs over time
- Weight: Pixel-area based weight index

To convert index → grams:
- Camera calibration
- Known bird weights
- Linear regression
