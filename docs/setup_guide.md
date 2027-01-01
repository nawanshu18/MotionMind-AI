# MotionMind AI - Setup Guide

## Prerequisites

- Python 3.10+
- ComfyUI running locally or remotely
- NVIDIA GPU (recommended) or cloud GPU access

## Installation

### 1. Clone Repository
```bash
git clone https://github.com/nawanshu18/MotionMind-AI.git
cd MotionMind-AI/video_engine
```

### 2. Create Virtual Environment
```bash
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Linux/Mac
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

**If network issues prevent pip install:**
```bash
# Install from local PyPI mirror or download wheels
pip install --no-index --find-links=/path/to/wheels -r requirements.txt
```

### 4. Configure Environment
```bash
cp .env.example .env
# Edit .env with your settings
```

### 4. Configure ComfyUI (Required)

#### Local ComfyUI (CPU - Slow)
```bash
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
python main.py --listen 127.0.0.1 --port 8188 --cpu
```

#### ComfyUI with GPU (Recommended)
```bash
# Install with CUDA
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# Install WanVideo custom nodes
cd ComfyUI/custom_nodes
git clone https://github.com/kijai/ComfyUI-WanVideo.git
cd ComfyUI-WanVideo
pip install -r requirements.txt

# Download models to ComfyUI/models/
mkdir -p models/unet models/clip models/vae

# Download models (see docs/gpu_deployment_guide.md for URLs)
# Start ComfyUI
python main.py --listen 127.0.0.1 --port 8188
```

### 5. Run MotionMind API Server

```bash
# With environment variables
export API_PORT=8002
export COMFYUI_URL=http://127.0.0.1:8188
python -m motionmind.api

# Or with .env file
python -m motionmind.api
```

Server starts at: `http://localhost:8002`
API docs: `http://localhost:8002/docs`

### 6. Test the API

```bash
# Health check
curl http://localhost:8002/health

# Generate video
curl -X POST http://localhost:8002/api/v1/generate/video \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A cinematic car driving through a futuristic city",
    "duration": 5,
    "fps": 24
  }'

# Check job status (replace JOB_ID)
curl http://localhost:8002/api/v1/jobs/JOB_ID
```

## Windows PowerShell Commands

```powershell
# Setup
cd D:\MotionMindAI\video_engine
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env

# Run API
$env:API_PORT = "8002"
$env:COMFYUI_URL = "http://127.0.0.1:8188"
python -m motionmind.api
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError: fastapi` | `pip install fastapi uvicorn pydantic pydantic-settings python-dotenv` |
| `ModuleNotFoundError: dotenv` | `pip install python-dotenv` |
| ComfyUI connection failed | Check ComfyUI is running on port 8188 |
| GPU out of memory | Use `--lowvram --cpuvae` flags in ComfyUI |
| Model not found | Download models to `ComfyUI/models/unet|clip|vae/` |

## Project Structure

```
video_engine/
├── motionmind/           # Main Python package
├── workflows/            # ComfyUI workflow JSONs
├── outputs/              # Generated videos
├── tests/                # Unit tests
├── docs/                 # Documentation
├── requirements.txt      # Python dependencies
├── .env.example          # Environment template
└── README.md            # Project overview
```

## Running Tests

```bash
# Engine tests (no GPU needed)
python -m unittest tests.test_engine -v

# Legacy client tests
cd scripts && python -m unittest test_video_client -v
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `API_HOST` | 0.0.0.0 | API server host |
| `API_PORT` | 8002 | API server port |
| `COMFYUI_URL` | http://127.0.0.1:8188 | ComfyUI URL |
| `WORKFLOWS_DIR` | workflows | Workflow JSON directory |
| `OUTPUTS_DIR` | outputs | Output directory |
| `DEFAULT_TIMEOUT` | 1800 | Generation timeout (seconds) |
| `POLL_INTERVAL` | 5 | Status poll interval (seconds) |
| `MAX_RETRIES` | 3 | ComfyUI retry attempts |
| `LOG_LEVEL` | INFO | Logging level |

## Support

- API docs: `http://localhost:8002/docs`
- Health check: `http://localhost:8002/health`
- Issues: GitHub repository