# MotionMind AI - GPU Deployment Guide

## Overview
This guide covers deploying the MotionMind AI Video Generation Engine on GPU-enabled infrastructure for Wan 2.2 inference.

## Why GPU is Required

| Component | CPU (Intel Iris Xe) | GPU (RTX 4090) |
|-----------|---------------------|----------------|
| Wan 2.2 5B Model | ~10 GB RAM | ~18 GB VRAM |
| UMT5 XXL Text Encoder | ~2 GB RAM | ~2 GB VRAM |
| VAE Decoder | ~400 MB RAM | ~400 MB VRAM |
| **Inference Time (5s video)** | 30-60 minutes | 30-60 seconds |

**Local CPU inference is technically possible but impractical for production.**

## Wan 2.2 Model Requirements

### Text-to-Video Workflow (`wan22_5b_text_to_video_api.json`)
| Model | Size | Location |
|-------|------|----------|
| `wan2.2_t2v_5B_fp16.safetensors` | ~10 GB | `ComfyUI/models/unet/` |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | ~2 GB | `ComfyUI/models/clip/` |
| `wan2.2_vae.safetensors` | ~400 MB | `ComfyUI/models/vae/` |

### Image-to-Video Workflow (`wan22_5b_image_to_video_api.json`)
| Model | Size | Location |
|-------|------|----------|
| `wan2.2_ti2v_5B_fp16.safetensors` | ~10 GB | `ComfyUI/models/unet/` |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | ~2 GB | `ComfyUI/models/clip/` |
| `wan2.2_vae.safetensors` | ~400 MB | `ComfyUI/models/vae/` |

## GPU Requirements

| GPU | VRAM | Expected Speed (5s video) | Recommended |
|-----|------|---------------------------|-------------|
| RTX 3060 12GB | 12 GB | 3-8 min | Minimum |
| RTX 4060 Ti 16GB | 16 GB | 2-4 min | Good |
| RTX 4070 Ti 16GB | 16 GB | 1-2 min | Better |
| RTX 4080 16GB | 16 GB | 1-2 min | Better |
| RTX 4090 24GB | 24 GB | 30-60 sec | Optimal |
| A100 40GB | 40 GB | 20-40 sec | Production |
| A100 80GB | 80 GB | 15-30 sec | Best |

**Minimum: 12 GB VRAM (RTX 3060 12GB)**

## Remote ComfyUI Setup

### Option 1: RunPod (Recommended for Testing)
```bash
# 1. Create account at runpod.io
# 2. Rent GPU pod (RTX 4090 ~$0.69/hr, A100 ~$1.19/hr)
# 3. Use template: "ComfyUI" or "PyTorch"
# 4. Expose port 8188
```

### Option 2: Lambda Labs
```bash
# 1. Create account at lambdalabs.com
# 2. Launch instance with GPU
# 3. Install ComfyUI manually or use their template
```

### Option 3: Custom Server
```bash
# On GPU server:
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# Install WanVideo nodes
cd custom_nodes
git clone https://github.com/kijai/ComfyUI-WanVideo.git
cd ComfyUI-WanVideo
pip install -r requirements.txt

# Download models to models/unet/, models/clip/, models/vae/
# Start ComfyUI
python main.py --listen 0.0.0.0 --port 8188
```

## Connecting MotionMind Engine to Remote ComfyUI

### Method 1: Environment Variable
```bash
export COMFYUI_URL=http://your-gpu-server:8188
python -m motionmind.api
```

### Method 2: Python Code
```python
from motionmind import create_engine

engine = create_engine(comfyui_url="http://your-gpu-server:8188")
```

### Method 3: .env File
```bash
# .env
COMFYUI_URL=http://your-gpu-server:8188
API_PORT=8002
```

## Model Download Instructions

### Required Models (Download to ComfyUI/models/)

```bash
# On GPU server, create directories
mkdir -p ComfyUI/models/unet ComfyUI/models/clip ComfyUI/models/vae

# Text-to-Video model
wget -O ComfyUI/models/unet/wan2.2_t2v_5B_fp16.safetensors \
  "https://huggingface.co/Wan-AI/Wan2.2-T2V-5B/resolve/main/wan2.2_t2v_5B_fp16.safetensors"

# Image-to-Video model
wget -O ComfyUI/models/unet/wan2.2_ti2v_5B_fp16.safetensors \
  "https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B/resolve/main/wan2.2_ti2v_5B_fp16.safetensors"

# CLIP Text Encoder
wget -O ComfyUI/models/clip/umt5_xxl_fp8_e4m3fn_scaled.safetensors \
  "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"

# VAE
wget -O ComfyUI/models/vae/wan2.2_vae.safetensors \
  "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors"
```

### Install Custom Nodes
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/kijai/ComfyUI-WanVideo.git
cd ComfyUI-WanVideo
pip install -r requirements.txt
```

## Firewall & Network

| Port | Purpose |
|------|---------|
| 8188 | ComfyUI API (must be accessible from MotionMind API) |
| 8002 | MotionMind API (default) |

Ensure MotionMind API server can reach ComfyUI on port 8188.

## Verifying GPU Setup

```bash
# Check GPU availability in ComfyUI
curl http://your-gpu-server:8188/system_stats

# Expected response includes GPU info:
{
  "devices": [
    {
      "name": "NVIDIA GeForce RTX 4090",
      "vram_total": 24576,
      "vram_free": 18432,
      "type": "cuda"
    }
  ]
}
```

## Cost Estimates (RunPod Pricing)

| GPU | Hourly | 5s Video | Cost/Video |
|-----|--------|----------|------------|
| RTX 4090 | $0.69/hr | 45 sec | $0.009 |
| A100 40GB | $1.19/hr | 30 sec | $0.010 |
| A100 80GB | $2.50/hr | 20 sec | $0.014 |

**Estimated: ~$0.01 per 5-second video on cloud GPU**

## Local Development (CPU Only)

For development without GPU:
```bash
# Start ComfyUI in CPU mode (very slow)
python main.py --listen 127.0.0.1 --port 8188 --cpu

# Set longer timeouts in .env
DEFAULT_TIMEOUT=3600  # 1 hour
```

**Expected: 30-60 minutes per 5-second video on Intel Iris Xe**

## Troubleshooting

| Issue | Solution |
|-------|----------|
| CUDA out of memory | Use `--lowvram --cpuvae` flags, reduce resolution |
| Model not found | Verify models in correct ComfyUI/models/ subdirectories |
| Connection refused | Check ComfyUI is running and port 8188 accessible |
| Slow generation | Check GPU utilization with `nvidia-smi` |
| Model version mismatch | Ensure WanVideo nodes match model versions |

## Security Notes

- ComfyUI has no built-in authentication
- Use VPN/firewall to restrict access to port 8188
- Consider reverse proxy with auth for production
- Never expose ComfyUI directly to internet

## Cost Optimization

1. Use spot/preemptible instances for batch jobs
2. Stop instances when not in use
3. Batch multiple generations per GPU session
4. Use appropriate GPU size for workload