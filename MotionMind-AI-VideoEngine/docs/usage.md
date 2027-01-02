# Usage Guide — MotionMind AI Video Engine

> This guide will be expanded as development phases complete.
> Current status: Phase 1 (architecture). Generation APIs available from Phase 8.

---

## Importing the Engine

```python
from video_engine import VideoEngine

engine = VideoEngine()
```

---

## Text-to-Video (Phase 8)

```python
result = engine.generate_video(
    prompt="Aerial mountain landscape at sunrise with golden light",
    negative_prompt="blurry, low quality, shaky",
    duration=5,
    width=832,
    height=480,
    fps=16,
    seed=42,  # use -1 for random
)

if result.is_successful():
    print(f"Generated: {result.output_path}")
    print(f"Duration:  {result.metadata.duration}s")
    print(f"Codec:     {result.metadata.codec}")
else:
    print(f"Failed: {result.error}")
```

---

## Image-to-Video (Phase 9)

```python
result = engine.generate_video_from_image(
    image_path="inputs/scene_frame.png",
    motion_prompt="Camera slowly pans right across the landscape",
    negative_prompt="shaky, blurry",
    duration=5,
    seed=-1,
)

if result.is_successful():
    print(f"Generated: {result.output_path}")
```

---

## Multi-Scene Generation (Phase 10)

```python
project_data = {
    "project_id": "demo_001",
    "scenes": [
        {
            "scene_id": 1,
            "prompt": "Aerial mountain landscape at sunrise",
            "duration": 5
        },
        {
            "scene_id": 2,
            "prompt": "A beautiful waterfall in a green forest",
            "duration": 5
        },
        {
            "scene_id": 3,
            "image_path": "inputs/city_night.png",
            "prompt": "Camera slowly zooms in on the city lights",
            "duration": 4
        }
    ],
    "default_width": 832,
    "default_height": 480,
    "default_fps": 16
}

result = engine.generate_multiple_scenes(project_data)

print(f"Completed: {result.completed_scenes}/{result.total_scenes}")

for scene_result in result.results:
    if scene_result.is_successful():
        print(f"  Scene {scene_result.scene_id}: {scene_result.output_path}")
    else:
        print(f"  Scene {scene_result.scene_id}: FAILED — {scene_result.error}")

# output_paths is a list of individual clip files — pass to Jayesh for composition
output_paths = [r.output_path for r in result.results if r.is_successful()]
```

---

## Result Format

All generation methods return a `GenerationResult`:

```python
@dataclass
class GenerationResult:
    job_id: str                # UUID
    scene_id: int | None       # Present for multi-scene jobs
    project_id: str | None     # Present for multi-scene jobs
    status: str                # "pending" | "running" | "completed" | "failed"
    mode: str                  # "text_to_video" | "image_to_video"
    output_path: str | None    # Path to generated .mp4
    metadata: VideoMetadata    # Verified by FFprobe
    error: str | None          # Error message on failure
    generation_time_seconds: float | None
```

`VideoMetadata` contains values **measured from the actual file**, not assumed from input:

```python
@dataclass
class VideoMetadata:
    duration: float    # seconds
    width: int         # pixels
    height: int        # pixels
    fps: float         # frames per second
    codec: str         # e.g. "h264"
    file_size: int     # bytes
    frame_count: int
```

---

## Engine Status Check

```python
status = engine.get_engine_status()
print(status)
# {
#   "engine_version": "0.1.0",
#   "phase": 1,
#   "comfyui_url": "http://127.0.0.1:8188",
#   "output_dir": "C:\\...\\outputs",
#   ...
# }
```

---

## Configuration

All settings are in `.env`. Key variables:

```
COMFYUI_BASE_URL=http://127.0.0.1:8188
COMFYUI_TIMEOUT=600
OUTPUT_DIR=outputs
LOG_LEVEL=INFO
DRY_RUN=false
```

See `.env.example` for the full list with descriptions.
