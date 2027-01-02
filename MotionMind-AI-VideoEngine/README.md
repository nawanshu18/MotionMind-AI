# MotionMind AI — Video Engine

**Module:** AI Video and Image Generation Engine
**Team Member:** Vaibhav
**Project:** MotionMind AI (College Team Project)

---

## Module Responsibility

This module is exclusively responsible for AI-powered video and image generation. It receives already-prepared prompts and structured scene data, generates individual video clips using locally running open-source AI models through ComfyUI, and returns output paths with metadata.

This module does **not** implement:
- Frontend or UI (Tanuja)
- Prompt processing, script generation or scene segmentation (Mukta)
- Video merging, audio, transitions or final composition (Jayesh)
- Main backend, APIs, authentication or database (Nawanshu)

---

## What This Module Does

1. Accepts structured scene input (prompts, duration, resolution settings)
2. Submits generation workflows to a locally running ComfyUI instance
3. Monitors generation progress and job status
4. Retrieves completed video output files
5. Validates generated outputs using FFprobe
6. Returns structured results with output paths and verified metadata
7. Handles generation errors and retries
8. Reports hardware compatibility and model recommendations

---

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| AI Generation Backend | ComfyUI (local) |
| Model Candidates | Wan 2.2 / Wan 2.1 / LTX-Video |
| Deep Learning | PyTorch + CUDA |
| HTTP Client | HTTPX |
| Data Validation | Pydantic v2 |
| Output Inspection | FFprobe |
| Testing | Pytest |
| Configuration | python-dotenv |

---

## Project Structure

```
MotionMind-AI-VideoEngine/
│
├── video_engine/           # Core generation engine
│   ├── __init__.py         # Public API surface
│   ├── engine.py           # Main engine entry point
│   ├── text_to_video.py    # Text-to-video generation
│   ├── image_to_video.py   # Image-to-video generation
│   ├── multi_scene.py      # Multi-scene batch generation
│   ├── generation_manager.py  # Job lifecycle management
│   ├── workflow_manager.py    # ComfyUI workflow handling
│   └── output_manager.py      # Output retrieval and validation
│
├── comfyui/                # ComfyUI integration layer
│   ├── __init__.py
│   ├── client.py           # HTTP client for ComfyUI API
│   ├── connection.py       # Connection checking and health
│   ├── queue_manager.py    # Job queue monitoring
│   └── history.py          # Generation history retrieval
│
├── workflows/              # ComfyUI workflow JSON files
│   └── README.md
│
├── models/                 # Model documentation and configs
│   └── README.md
│
├── inputs/                 # Input images for image-to-video
│
├── outputs/                # Generated video output files
│
├── scripts/                # Standalone utility scripts
│   ├── hardware_check.py   # Hardware and GPU detection (Phase 2)
│   ├── comfyui_check.py    # ComfyUI availability check (Phase 5)
│   ├── test_text_to_video.py   # Manual generation test (Phase 8)
│   └── test_image_to_video.py  # Manual generation test (Phase 9)
│
├── tests/                  # Automated test suite
│   ├── test_client.py
│   ├── test_engine.py
│   ├── test_workflows.py
│   └── test_output.py
│
├── docs/                   # Documentation
│   ├── architecture.md
│   ├── installation.md
│   ├── model_comparison.md
│   └── usage.md
│
├── .env.example            # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Quick Start

> Full setup instructions are in `docs/installation.md`.

```bash
# 1. Create and activate virtual environment
python -m venv venv
venv\Scripts\activate   # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy and configure environment
copy .env.example .env

# 4. Run hardware check (Phase 2)
python scripts/hardware_check.py

# 5. Start ComfyUI externally, then verify connection
python scripts/comfyui_check.py
```

---

## Input Interface

The engine expects structured input prepared by Mukta's prompt-processing module:

```python
from video_engine import VideoEngine

engine = VideoEngine()

# Text-to-video
result = engine.generate_video(
    prompt="Aerial mountain landscape at sunrise",
    duration=5,
    width=832,
    height=480,
    fps=16
)

# Image-to-video
result = engine.generate_video_from_image(
    image_path="inputs/scene_frame.png",
    motion_prompt="Camera slowly pans right",
    duration=5
)

# Multi-scene batch
result = engine.generate_multiple_scenes({
    "project_id": "demo_001",
    "scenes": [
        {"scene_id": 1, "prompt": "...", "duration": 5},
        {"scene_id": 2, "prompt": "...", "duration": 5}
    ]
})
```

---

## Output Format

```python
{
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "completed",          # pending | running | completed | failed
    "output_path": "outputs/scene_1_20240115_143022.mp4",
    "metadata": {
        "duration": 5.0,
        "width": 832,
        "height": 480,
        "fps": 16.0,
        "codec": "h264",
        "file_size": 12345678
    },
    "error": None
}
```

For a real generated file, metadata reflects values **measured** by FFprobe,
not assumed from the request. In `DRY_RUN` mode, the result is simulated:
the reported metadata is placeholder data and the output file does not exist.

---

## Development Phases

| Phase | Description | Status |
|---|---|---|
| 1 | Project Initialisation | ✅ Complete |
| 2 | Hardware Inspection | ✅ Complete |
| 3 | Model Research and Selection | ✅ Complete |
| 4 | Python Environment | ✅ Complete |
| 5 | ComfyUI Setup | ✅ Complete |
| 6 | Model and Workflow Setup | ✅ Complete |
| 7 | ComfyUI Python Client | ✅ Complete |
| 8 | Text-to-Video | ✅ Complete |
| 9 | Image-to-Video | ✅ Complete |
| 10 | Multi-Scene Generation | ✅ Complete |
| 11 | Testing and Optimisation | ✅ Complete |
| 12 | Final Verification | ✅ Complete |

---

## Workflow and Verification Status

The project includes separate Wan 2.1 T2V/I2V and Wan 2.2 TI2V-5B T2V/I2V
API-format workflow files. Wan 2.1 remains the configured active model;
Wan 2.2 has separate workflow defaults and is not silently selected.

Automated checks validate workflow structure, required inputs, model
component filenames, parameter injection, and FPS/frame-count consistency.
This is **structural validation only**. No live ComfyUI submission, real
model inference, or generated MP4 output has been verified; see
[docs/limitations.md](docs/limitations.md).

---

## Integration Notes for Nawanshu (Main Backend)

When integrating this module into the main MotionMind AI backend:

- Import `VideoEngine` from `video_engine`
- Pass structured scene data (produced by Mukta's module) directly
- Receive a list of `GenerationResult` objects with output paths and metadata
- This module manages its own internal job state during generation; the main backend should use the returned results for its own persistence layer
- The engine does not expose HTTP endpoints — Nawanshu's FastAPI layer should wrap it

---

## Licence Notes

Model licences are evaluated in `docs/model_comparison.md`. No model weights are bundled here. This project does not use paid or cloud-hosted generation APIs.
