# MotionMind AI - Installation Guide

## Prerequisites

### System Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| OS | Windows 10/11, Linux, macOS | Linux (Ubuntu 22.04+) |
| Python | 3.10+ | 3.11+ |
| RAM | 16 GB | 32 GB+ |
| GPU | NVIDIA 8GB VRAM | NVIDIA 24GB VRAM (RTX 4090) |
| Disk | 50 GB free | 100 GB+ free (SSD/NVMe) |

### Required Software

1. **Python 3.10+** - [Download](https://python.org/downloads)
2. **Git** - [Download](https://git-scm.com/)
3. **ComfyUI** - [Repository](https://github.com/comfyanonymous/ComfyUI)
4. **FFmpeg** (for video processing) - [Download](https://ffmpeg.org/download.html)

---

## Step-by-Step Installation

### 1. Install ComfyUI

```bash
# Clone ComfyUI
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# Install ComfyUI dependencies
pip install -r requirements.txt

# For NVIDIA GPU (CUDA 12.1):
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# For AMD GPU (ROCm):
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/rocm6.0

# For CPU only:
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
```

### 2. Install Wan 2.2 Custom Nodes

```bash
cd ComfyUI/custom_nodes

# Install ComfyUI-WanVideo (provides Wan22 nodes)
git clone https://github.com/kijai/ComfyUI-WanVideo.git
cd ComfyUI-WanVideo
pip install -r requirements.txt
```

### 3. Download Models

Create model directories and download:

```bash
cd ComfyUI/models

# UNet models
mkdir -p unet
cd unet

# Text-to-Video model
wget https://huggingface.co/Wan-AI/Wan2.2-T2V-5B/resolve/main/wan2.2_t2v_5B_fp16.safetensors

# Image-to-Video model
wget https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B/resolve/main/wan2.2_ti2v_5B_fp16.safetensors

# CLIP text encoder
mkdir -p ../clip
cd ../clip
wget https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors

# VAE
mkdir -p ../vae
cd ../vae
wget https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors
```

### 4. Install MotionMind AI Engine

```bash
# Navigate to project
cd /path/to/video_engine

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# Install core dependencies
pip install requests pymediainfo

# Install API dependencies (optional)
pip install fastapi uvicorn pydantic

# Install test dependencies
pip install pytest
```

### 5. Configure Paths

Edit `motionmind/config.py` or use `EngineConfig`:

```python
from motionmind import EngineConfig
from pathlib import Path

config = EngineConfig(
    comfyui_url="http://127.0.0.1:8188",  # ComfyUI address
    workflows_dir=Path("workflows"),       # Workflow JSON files
    outputs_dir=Path("outputs"),           # Generated outputs
    default_timeout=1800,                  # 30 min timeout
    poll_interval=5,                       # Status check interval
)
```

### 6. Start ComfyUI

```bash
cd ComfyUI
source venv/bin/activate
python main.py --listen 127.0.0.1 --port 8188
```

For GPU acceleration:
```bash
python main.py --listen 127.0.0.1 --port 8188 --gpu-only
```

For CPU only:
```bash
python main.py --listen 127.0.0.1 --port 8188 --cpu
```

### 7. Verify Installation

```bash
# Test ComfyUI connection
curl http://127.0.0.1:8188/system_stats

# Test MotionMind engine
cd /path/to/video_engine
source .venv/bin/activate
python -c "
from motionmind import create_engine
engine = create_engine()
print('Connected:', engine.check_connection())
print('Workflows:', engine.get_available_workflows())
"
```

### 8. Run Tests

```bash
cd /path/to/video_engine

# Run engine tests
python -m unittest tests.test_engine -v

# Run client tests
python -m unittest scripts.test_video_client -v
```

---

## Docker Installation (Alternative)

### Dockerfile

```dockerfile
FROM nvidia/cuda:12.1-devel-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y \
    python3.11 python3.11-venv python3.11-dev \
    git ffmpeg wget \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install ComfyUI
RUN git clone https://github.com/comfyanonymous/ComfyUI.git /app/ComfyUI
WORKDIR /app/ComfyUI
RUN python3.11 -m venv venv && \
    . venv/bin/activate && \
    pip install -r requirements.txt && \
    pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# Install WanVideo nodes
RUN git clone https://github.com/kijai/ComfyUI-WanVideo.git /app/ComfyUI/custom_nodes/ComfyUI-WanVideo && \
    cd /app/ComfyUI/custom_nodes/ComfyUI-WanVideo && \
    pip install -r requirements.txt

# Download models
RUN mkdir -p /app/ComfyUI/models/unet /app/ComfyUI/models/clip /app/ComfyUI/models/vae
RUN wget -O /app/ComfyUI/models/unet/wan2.2_t2v_5B_fp16.safetensors \
    https://huggingface.co/Wan-AI/Wan2.2-T2V-5B/resolve/main/wan2.2_t2v_5B_fp16.safetensors
RUN wget -O /app/ComfyUI/models/unet/wan2.2_ti2v_5B_fp16.safetensors \
    https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B/resolve/main/wan2.2_ti2v_5B_fp16.safetensors
RUN wget -O /app/ComfyUI/models/clip/umt5_xxl_fp8_e4m3fn_scaled.safetensors \
    https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors
RUN wget -O /app/ComfyUI/models/vae/wan2.2_vae.safetensors \
    https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors

# Install MotionMind
WORKDIR /app/video_engine
COPY . .
RUN . /app/ComfyUI/venv/bin/activate && pip install -e .

# Expose ports
EXPOSE 8188 8000

# Start script
COPY docker-entrypoint.sh /app/
RUN chmod +x /app/docker-entrypoint.sh
ENTRYPOINT ["/app/docker-entrypoint.sh"]
```

### docker-entrypoint.sh

```bash
#!/bin/bash

# Start ComfyUI
cd /app/ComfyUI
source venv/bin/activate
python main.py --listen 0.0.0.0 --port 8188 &

# Wait for ComfyUI
sleep 10

# Start MotionMind API
cd /app/video_engine
source venv/bin/activate
python -m motionmind.api
```

### Build and Run

```bash
docker build -t motionmind-video .
docker run -d --gpus all -p 8188:8188 -p 8000:8000 motionmind-video
```

---

## Troubleshooting

### ComfyUI Won't Start

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError: torch` | Reinstall torch with correct CUDA version |
| `CUDA out of memory` | Use `--cpu` flag or reduce batch size |
| `Address already in use` | Change port with `--port 8189` |
| Custom nodes not loading | Check `custom_nodes/ComfyUI-WanVideo` requirements |

### Model Errors

| Error | Solution |
|-------|----------|
| `Model not found: wan2.2_t2v_5B_fp16.safetensors` | Download to `ComfyUI/models/unet/` |
| `CLIP model not found` | Download to `ComfyUI/models/clip/` |
| `VAE not found` | Download to `ComfyUI/models/vae/` |

### Connection Errors

| Error | Solution |
|-------|----------|
| `Connection refused` | ComfyUI not running or wrong URL |
| `Timeout` | Increase `default_timeout` in EngineConfig |
| `Invalid workflow` | Validate workflow in ComfyUI first |

### Python Environment

```bash
# Recreate venv if corrupted
rm -rf .venv
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install requests pymediainfo fastapi uvicorn pydantic
```

---

## Verification Checklist

After installation, verify:

- [ ] ComfyUI starts without errors
- [ ] `curl http://127.0.0.1:8188/system_stats` returns JSON
- [ ] WanVideo nodes appear in ComfyUI (right-click → WanVideo)
- [ ] Models listed in ComfyUI model dropdown
- [ ] MotionMind engine connects: `engine.check_connection()` returns dict
- [ ] Tests pass: `python -m unittest tests.test_engine -v`
- [ ] API starts: `python -m motionmind.api`
- [ ] `curl http://localhost:8000/health` returns `{"status":"ok"}`

---

## Performance Tuning

### For NVIDIA GPU

```bash
# ComfyUI launch with optimizations
python main.py --listen 127.0.0.1 --port 8188 \
    --gpu-only \
    --highvram \
    --disable-smart-memory
```

### For Low VRAM (< 12GB)

```bash
python main.py --listen 127.0.0.1 --port 8188 \
    --lowvram \
    --cpuvae
```

### Engine Config

```python
config = EngineConfig(
    default_timeout=3600,  # 1 hour for slow hardware
    poll_interval=10,      # Less frequent polling
    max_retries=5,
)
```

---

## Updating

```bash
# Update ComfyUI
cd ComfyUI
git pull
source venv/bin/activate
pip install -r requirements.txt

# Update WanVideo
cd custom_nodes/ComfyUI-WanVideo
git pull
pip install -r requirements.txt

# Update MotionMind
cd /path/to/video_engine
git pull
source .venv/bin/activate
pip install -r requirements.txt  # if exists
```