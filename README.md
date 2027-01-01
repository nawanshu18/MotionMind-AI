# MotionMind AI - Video Generation Engine

A modular, production-ready AI video and image generation module using **Wan 2.2** and **ComfyUI**, designed for integration with the MotionMind AI backend.

## Features

- **Text-to-Video Generation** - Generate videos from text prompts using Wan 2.2
- **Image-to-Video Generation** - Animate static images with motion prompts
- **Text-to-Image Generation** - Generate still images from text
- **Modular Architecture** - Clean separation of concerns (config, workflow, client, job, output, engine)
- **Async Job Management** - Background processing with status tracking
- **REST API** - FastAPI-based backend integration (when FastAPI is available)
- **Comprehensive Testing** - Full test coverage with mocking (no GPU required)
- **Structured Logging** - Detailed logging for debugging and monitoring

## Architecture

```
motionmind/
├── config.py       # Configuration management (VideoConfig, ImageConfig, EngineConfig)
├── workflow.py     # Workflow loading, validation, parameter application
├── client.py       # ComfyUI API client (queue, wait, download, upload)
├── job.py          # Job management (status, callbacks, statistics)
├── output.py       # Output organization and metadata
├── engine.py       # Main orchestration engine
├── api.py          # FastAPI REST endpoints (optional)
├── exceptions.py   # Custom exception hierarchy
└── __init__.py     # Package exports
```

## Requirements

- **Python 3.10+** (tested on 3.10 and 3.13)
- **ComfyUI** running locally or remotely
- **Wan 2.2 Models** (see Model Requirements below)
- **16 GB+ System RAM** (for CPU inference)
- **NVIDIA GPU** recommended for faster generation (not required)

## Installation

```bash
# Clone or navigate to the project
cd video_engine

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment (optional)
cp .env.example .env
# Edit .env with your settings
```

### Environment Configuration

Copy `.env.example` to `.env` and customize:

```bash
# API Server (default port 8002)
API_HOST=0.0.0.0
API_PORT=8002

# ComfyUI (default local)
COMFYUI_URL=http://127.0.0.1:8188

# Paths
WORKFLOWS_DIR=workflows
OUTPUTS_DIR=outputs

# Generation defaults
DEFAULT_TIMEOUT=1800
POLL_INTERVAL=5
MAX_RETRIES=3
LOG_LEVEL=INFO
```

## Model Requirements

Place the following models in your ComfyUI `models/` directory:

| Model | Purpose | Workflow Types |
|-------|---------|----------------|
| `wan2.2_t2v_5B_fp16.safetensors` | Text-to-Video | `text_to_video` |
| `wan2.2_ti2v_5B_fp16.safetensors` | Text+Image-to-Video | `image_to_video` |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | Text Encoder (CLIP) | All |
| `wan2.2_vae.safetensors` | VAE Decoder | All |

**Note**: The workflow file `wan22_5b_text_to_video_api.json` currently uses `Wan22ImageToVideoLatent` (ti2v model), making it an **image-to-video** workflow despite the filename. A proper text-to-video workflow would use `Wan22TextToVideoLatent` with the t2v model.

## Quick Start

### Python API

```python
from motionmind import create_engine, WorkflowType

# Create engine
engine = create_engine(
    comfyui_url="http://127.0.0.1:8188",
    workflows_dir="workflows",
    outputs_dir="outputs"
)

# Check connection
if engine.check_connection():
    print("Connected to ComfyUI!")

# Generate video (text-to-video)
job = engine.generate_video(
    prompt="A cinematic car driving through a futuristic city at sunset",
    duration=5.0,
    fps=24,
    width=1280,
    height=704,
    steps=20,
    cfg=5.0,
    workflow_type=WorkflowType.TEXT_TO_VIDEO,
)

print(f"Job started: {job.job_id}")

# Poll for completion
import time
while True:
    result = engine.get_job_status(job.job_id)
    print(f"Status: {result.status.value}")
    if result.status in (JobStatus.COMPLETED, JobStatus.FAILED):
        break
    time.sleep(5)

if result.status == JobStatus.COMPLETED:
    print(f"Output: {result.output_paths}")
```

### Generate Video from Image

```python
from pathlib import Path

job = engine.generate_video_from_image(
    image_path=Path("input_image.png"),
    prompt="The car starts moving forward, wheels spinning",
    duration=3.0,
    fps=24,
)
```

### Generate Image

```python
job = engine.generate_image(
    prompt="A beautiful sunset over mountains, photorealistic",
    width=1024,
    height=1024,
    steps=20,
    cfg=7.0,
)
```

## Configuration

### EngineConfig

```python
from motionmind import EngineConfig
from pathlib import Path

config = EngineConfig(
    comfyui_url="http://127.0.0.1:8188",
    workflows_dir=Path("workflows"),
    outputs_dir=Path("outputs"),
    default_timeout=1800,  # 30 minutes
    poll_interval=5,
    max_retries=3,
    log_level="INFO",
)
```

### VideoConfig

```python
from motionmind import VideoConfig

config = VideoConfig(
    prompt="Your prompt here",
    negative_prompt="Things to avoid",
    duration=5.0,
    fps=24,
    width=1280,
    height=704,
    steps=20,
    cfg=5.0,
    seed=None,  # Random
    sampler_name="uni_pc",
    scheduler="simple",
)
```

**Important**: Wan 2.2 requires frame count = 4n + 1. The engine validates this automatically.

Valid frame counts (at 24 fps): 5 (0.17s), 9 (0.33s), 13 (0.5s), 17 (0.67s), 21 (0.83s), 25 (1s), 29, 33, 37, 41, 45, 49, 53, 57, 61, 65, 69, 73, 77, 81, 85, 89, 93, 97, 101, 105, 109, 113, 117, 121 (5s), ...

## REST API (FastAPI)

When FastAPI is installed, start the server:

```bash
python -m motionmind.api
```

Or with uvicorn directly (default port 8002):

```bash
uvicorn motionmind.api:create_app --factory --host 0.0.0.0 --port 8002
```

The API port is configurable via `API_PORT` environment variable (default: 8002).

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/api/v1/status` | System status |
| POST | `/api/v1/generate/video` | Generate video (text-to-video) |
| POST | `/api/v1/generate/video-from-image` | Generate video (image-to-video) |
| POST | `/api/v1/generate/image` | Generate image |
| GET | `/api/v1/jobs/{job_id}` | Get job status |
| GET | `/api/v1/jobs/{job_id}/result` | Get job result |
| POST | `/api/v1/jobs/{job_id}/cancel` | Cancel job |
| GET | `/api/v1/jobs` | List jobs |
| GET | `/api/v1/outputs` | List outputs |
| GET | `/api/v1/workflows` | List workflows |
| GET | `/api/v1/workflows/{type}/requirements` | Get workflow requirements |

### Example Request

```bash
curl -X POST http://localhost:8002/api/v1/generate/video \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A cinematic car driving through a futuristic city",
    "duration": 5,
    "fps": 24,
    "width": 1280,
    "height": 704
  }'
```

### Example Response

```json
{
  "job_id": "a1b2c3d4",
  "status": "queued",
  "output_path": null,
  "error": null,
  "prompt_id": "comfyui-prompt-uuid",
  "workflow_type": "text_to_video"
}
```

## Workflow Structure

### Supported Workflow Types

1. **Text-to-Video** (`text_to_video`)
   - Uses `Wan22TextToVideoLatent` node
   - Requires `wan2.2_t2v_5B_fp16.safetensors`
   - No input image needed

2. **Image-to-Video** (`image_to_video`)
   - Uses `Wan22ImageToVideoLatent` node
   - Requires `wan2.2_ti2v_5B_fp16.safetensors`
   - Requires input image upload

3. **Text-to-Image** (`text_to_image`)
   - Uses `EmptyLatentImage` node
   - Can use same models as video

### Required Nodes (per workflow type)

All workflows require these node types:
- `KSampler` - Sampling
- `CLIPTextEncode` (x2) - Positive & negative prompts
- `UNETLoader` - Model loading
- `CLIPLoader` - Text encoder
- `VAELoader` - VAE
- `VAEDecode` - Latent to pixels
- `CreateVideo` / `SaveImage` - Output
- `SaveVideo` - Video saving

## Testing

Run all tests (no GPU/ComfyUI required):

```bash
# From project root
python -m unittest tests.test_engine -v
python -m unittest scripts.test_video_client -v
```

Tests cover:
- Configuration validation
- Workflow loading and parameter application
- ComfyUI client (connection, queue, wait, download)
- Job management (create, status, callbacks, listing)
- Output management (save, list, metadata)
- Engine orchestration (mocked generation)
- API endpoints (when FastAPI available)

## Project Structure

```
video_engine/
├── motionmind/           # Main package
│   ├── __init__.py
│   ├── config.py
│   ├── workflow.py
│   ├── client.py
│   ├── job.py
│   ├── output.py
│   ├── engine.py
│   ├── api.py
│   └── exceptions.py
├── tests/                # Engine tests
│   └── test_engine.py
├── scripts/              # Legacy scripts
│   ├── generation_config.py
│   ├── workflow_manager.py
│   ├── validate_workflow.py
│   ├── video_client.py
│   ├── test_video_client.py
│   ├── inspect_workflow.py
│   └── inspect_videos.py
├── workflows/            # ComfyUI workflow JSON files
│   ├── wan22_5b_text_to_video_api.json
│   └── wan22_5b_image_to_video_api.json
├── outputs/              # Generated outputs
│   ├── wan22_5b_text_to_video.mp4
│   └── video_ComfyUI_00001_.mp4
├── models/               # Model files (empty - use ComfyUI models dir)
├── documentation/        # Reports
│   └── wan22_test_report.md
├── docs/                 # Documentation
│   ├── architecture.md
│   ├── workflows.md
│   ├── api_integration.md
│   ├── installation.md
│   ├── testing.md
│   ├── limitations.md
│   ├── model_requirements.md
│   ├── gpu_requirements.md
│   └── generation_examples.md
├── AUDIT_REPORT.md       # This audit
└── README.md             # This file
```

## Known Limitations

1. **No Local GPU Tested** - All generation tested via ComfyUI Cloud only
2. **Workflow Mismatch** - `wan22_5b_text_to_video_api.json` is actually image-to-video (uses `Wan22ImageToVideoLatent`)
3. **FastAPI Optional** - API server requires separate `pip install fastapi uvicorn pydantic`
4. **Model Paths** - Models must be in ComfyUI's `models/` directory, not project `models/`
5. **Image-to-Video Input** - Current workflow lacks image input node; requires workflow modification
6. **Frame Count Rule** - Wan 2.2 enforces 4n+1 frames; duration/FPS must comply

## GPU Requirements

| Configuration | VRAM | Speed | Notes |
|--------------|------|-------|-------|
| CPU Only (Intel Iris Xe) | N/A | ~30-60 min/video | Not recommended for production |
| NVIDIA RTX 3060 (12GB) | ~10GB | ~2-5 min/video | Minimum recommended |
| NVIDIA RTX 4090 (24GB) | ~18GB | ~30-60 sec/video | Optimal |
| Cloud (A100/H100) | 40-80GB | ~10-30 sec/video | Best for production |

## Development

### Adding New Workflows

1. Create workflow in ComfyUI
2. Export as API JSON
3. Place in `workflows/` directory
4. Update `WORKFLOW_REQUIREMENTS` in `workflow.py` if new node types needed

### Extending the Engine

The modular design allows easy extension:
- Add new config classes in `config.py`
- Add new workflow types in `workflow.py` (extend `WorkflowType` enum)
- Add new client methods in `client.py`
- Add new job statuses in `job.py`
- Add new output types in `output.py`

## License

Part of MotionMind AI project. Internal use only.

## Changelog

### v1.0.0 (2025-01-01)
- Initial modular architecture
- Configuration management
- Workflow validation and parameter application
- ComfyUI client with full API coverage
- Job management with callbacks
- Output organization with metadata
- Main GenerationEngine orchestration
- FastAPI REST API (optional)
- Comprehensive test suite (45+ tests)
- Documentation