
from fastapi import FastAPI, UploadFile, File
import shutil, os
from app.pipeline import analyze_video

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "OK"}

@app.post("/analyze_video")
async def analyze(video: UploadFile = File(...)):
    video_path = f"temp_{video.filename}"
    with open(video_path, "wb") as buffer:
        shutil.copyfileobj(video.file, buffer)

    result = analyze_video(video_path)
    return result
