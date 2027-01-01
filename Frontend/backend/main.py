# Test backend only: fakes generation. Replace with the real AI model pipeline.
import time, uuid
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="MotionMind AI")
jobs: dict[str, dict] = {}
SAMPLE = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"

class VideoRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=500)
    duration: Literal[5, 10, 15, 30]
    aspect_ratio: Literal["16:9", "9:16", "1:1"]
    style: str
    language: str

def view(job):
    progress = min(100, int((time.time() - job["created_at"]) * 10))
    done = progress == 100
    return {**job, "progress": progress, "status": "completed" if done else "processing",
            "video_url": SAMPLE if done else None}

def find(video_id):
    if video_id not in jobs:
        raise HTTPException(404, "Video not found")
    return jobs[video_id]

@app.post("/api/videos", status_code=201)
def create(req: VideoRequest):
    job = {**req.model_dump(), "id": str(uuid.uuid4()), "created_at": time.time()}
    jobs[job["id"]] = job
    return view(job)

@app.get("/api/videos")
def history():
    return [view(j) for j in reversed(jobs.values())]

@app.get("/api/videos/{video_id}")
def status(video_id: str):
    return view(find(video_id))

@app.delete("/api/videos/{video_id}", status_code=204)
def remove(video_id: str):
    find(video_id)
    del jobs[video_id]
