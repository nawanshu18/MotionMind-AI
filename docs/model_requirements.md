# MotionMind AI - Model Requirements

## Overview

This document specifies the model files required for each workflow type, their sources, and placement in ComfyUI.

## Required Models by Workflow Type

### Text-to-Video (`text_to_video`)

| Model File | Purpose | Size | Source |
|------------|---------|------|--------|
| `wan2.2_t2v_5B_fp16.safetensors` | Text-to-Video Diffusion Model (UNet) | ~10 GB | HuggingFace: `Wan-AI/Wan2.2-T2V-5B` |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | UMT5 Text Encoder (CLIP) | ~2 GB | HuggingFace: `Comfy-Org/Wan_2.2_ComfyUI_repackaged` |
| `wan2.2_vae.safetensors` | VAE Decoder | ~400 MB | HuggingFace: `Comfy-Org/Wan_2.2_ComfyUI_repackaged` |

### Image-to-Video (`image_to_video`)

| Model File | Purpose | Size | Source |
|------------|---------|------|--------|
| `wan2.2_ti2v_5B_fp16.safetensors` | Text+Image-to-Video Diffusion Model (UNet) | ~10 GB | HuggingFace: `Wan-AI/Wan2.2-TI2V-5B` |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | UMT5 Text Encoder (CLIP) | ~2 GB | Same as above |
| `wan2.2_vae.safetensors` | VAE Decoder | ~400 MB | Same as above |

### Text-to-Image (`text_to_image`)

| Model File | Purpose | Size | Source |
|------------|---------|------|--------|
| `wan2.2_t2v_5B_fp16.safetensors` OR `wan2.2_ti2v_5B_fp16.safetensors` | Diffusion Model (supports both) | ~10 GB | Same as above |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | UMT5 Text Encoder | ~2 GB | Same as above |
| `wan2.2_vae.safetensors` | VAE Decoder | ~400 MB | Same as above |

## Model Directory Structure

**ComfyUI Models Directory** (NOT project `models/`):
```
ComfyUI/
├── models/
│   ├── unet/
│   │   ├── wan2.2_t2v_5B_fp16.safetensors      # For text-to-video
│   │   └── wan2.2_ti2v_5B_fp16.safetensors     # For image-to-video
│   ├── clip/
│   │   └── umt5_xxl_fp8_e4m3fn_scaled.safetensors
│   └── vae/
│       └── wan2.2_vae.safetensors
```

## Download Instructions

### Option 1: HuggingFace CLI (Recommended)

```bash
# Install huggingface_hub
pip install huggingface_hub

# Download all models
huggingface-cli download Wan-AI/Wan2.2-T2V-5B \
    --local-dir ComfyUI/models/unet \
    --include "wan2.2_t2v_5B_fp16.safetensors"

huggingface-cli download Wan-AI/Wan2.2-TI2V-5B \
    --local-dir ComfyUI/models/unet \
    --include "wan2.2_ti2v_5B_fp16.safetensors"

huggingface-cli download Comfy-Org/Wan_2.2_ComfyUI_repackaged \
    --local-dir ComfyUI/models \
    --include "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors" \
    --include "split_files/vae/wan2.2_vae.safetensors"

# Move to correct locations
mv ComfyUI/models/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors \
   ComfyUI/models/clip/
mv ComfyUI/models/split_files/vae/wan2.2_vae.safetensors \
   ComfyUI/models/vae/
```

### Option 2: Direct Download (wget/curl)

```bash
cd ComfyUI/models

# UNet models
mkdir -p unet
cd unet

# Text-to-Video
wget -O wan2.2_t2v_5B_fp16.safetensors \
  "https://huggingface.co/Wan-AI/Wan2.2-T2V-5B/resolve/main/wan2.2_t2v_5B_fp16.safetensors"

# Image-to-Video
wget -O wan2.2_ti2v_5B_fp16.safetensors \
  "https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B/resolve/main/wan2.2_ti2v_5B_fp16.safetensors"

# CLIP
mkdir -p ../clip
cd ../clip
wget -O umt5_xxl_fp8_e4m3fn_scaled.safetensors \
  "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"

# VAE
mkdir -p ../vae
cd ../vae
wget -O wan2.2_vae.safetensors \
  "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors"
```

### Option 3: ComfyUI Manager (GUI)

1. Open ComfyUI in browser
2. Click "Manager" button
3. Search "WanVideo" or "Wan 2.2"
4. Install models via manager UI

## Model Specifications

### Wan 2.2 T2V 5B (Text-to-Video)

- **Architecture**: Diffusion Transformer (DiT)
- **Parameters**: 5 Billion
- **Precision**: FP16 (half precision)
- **Context Length**: 512 tokens (UMT5)
- **Max Frames**: 121 (4n+1 rule)
- **Resolution**: 1280x704 (native), supports 832x480, 1280x704, 1280x720
- **FPS**: 16-24 (native 24)

### Wan 2.2 TI2V 5B (Text+Image-to-Video)

- **Architecture**: Diffusion Transformer (DiT) with image conditioning
- **Parameters**: 5 Billion
- **Precision**: FP16
- **Image Input**: 1280x704 (same as video resolution)
- **Max Frames**: 121 (4n+1 rule)
- **Supports**: First frame conditioning, motion control

### UMT5 XXL (Text Encoder)

- **Architecture**: UMT5-XXL (Google's multilingual T5)
- **Parameters**: ~4.8 Billion
- **Precision**: FP8 E4M3FN (quantized)
- **Context**: 512 tokens
- **Languages**: 100+ (multilingual)

### Wan 2.2 VAE

- **Architecture**: Variational Autoencoder
- **Latent Channels**: 16
- **Downsample Factor**: 8x spatial, 4x temporal
- **Precision**: FP16/FP32

## VRAM Requirements

| Model Combination | Minimum VRAM | Recommended VRAM | Notes |
|------------------|--------------|------------------|-------|
| T2V + UMT5 + VAE | 10 GB | 12 GB+ | With `--lowvram` |
| TI2V + UMT5 + VAE | 10 GB | 12 GB+ | With `--lowvram` |
| T2V + UMT5 + VAE (no offload) | 16 GB | 24 GB | Full GPU |
| TI2V + UMT5 + VAE (no offload) | 18 GB | 24 GB | Full GPU |

### Memory Optimization Flags

```bash
# Low VRAM (8-12 GB)
python main.py --lowvram --cpuvae

# Medium VRAM (12-16 GB)
python main.py --normalvram

# High VRAM (16-24 GB)
python main.py --highvram

# Maximum VRAM (24 GB+)
python main.py --highvram --disable-smart-memory
```

## Quantization Options

### FP8 Quantization (UMT5)

The UMT5 model uses FP8 E4M3FN quantization for reduced memory:
- Original: ~18 GB (FP16)
- Quantized: ~2 GB (FP8)
- Quality impact: Minimal

### UNet Quantization (Experimental)

```bash
# For lower VRAM, consider quantized UNet (community builds)
# Not officially supported, use at own risk
```

## Model Verification

### Check Models Loaded

```bash
# In ComfyUI browser console
# Right-click → WanVideo → Load WanVideo Model
# Should show available models in dropdown
```

### Verify via API

```python
from motionmind import create_engine

engine = create_engine()
stats = engine.get_system_stats()
print(stats)

# Check object info
info = engine.client.get_object_info("Wan22TextToVideoLatent")
print(info)
```

### Expected Model List in ComfyUI

After loading models, ComfyUI should show:

**UNet Loader Dropdown**:
- `wan2.2_t2v_5B_fp16.safetensors`
- `wan2.2_ti2v_5B_fp16.safetensors`

**CLIP Loader Dropdown**:
- `umt5_xxl_fp8_e4m3fn_scaled.safetensors`

**VAE Loader Dropdown**:
- `wan2.2_vae.safetensors`

## Troubleshooting

### Model Not Found

```
Error: Model not found: wan2.2_t2v_5B_fp16.safetensors
```

**Solutions**:
1. Verify file exists in `ComfyUI/models/unet/`
2. Restart ComfyUI after adding models
3. Check filename matches exactly (case-sensitive on Linux)

### Wrong Model for Workflow

```
Error: Wan22TextToVideoLatent requires t2v model
```

**Solution**: Use `wan2.2_t2v_5B_fp16.safetensors` for text-to-video, `wan2.2_ti2v_5B_fp16.safetensors` for image-to-video.

### OOM Errors

```
RuntimeError: CUDA out of memory
```

**Solutions**:
1. Use `--lowvram --cpuvae` flags
2. Reduce resolution (1280x704 → 896x512)
3. Reduce frame count (shorter duration)
4. Enable model offloading in ComfyUI settings

### Slow Generation

**Solutions**:
1. Use `--highvram` if VRAM permits
2. Use `--disable-smart-memory` for RTX 40-series
3. Ensure CUDA version matches PyTorch (12.1 for PyTorch 2.3+)

## Model Updates

### Check for Updates

```bash
# HuggingFace repos
# Wan-AI/Wan2.2-T2V-5B
# Wan-AI/Wan2.2-TI2V-5B
# Comfy-Org/Wan_2.2_ComfyUI_repackaged
```

### Version Compatibility

| Component | Compatible Versions |
|-----------|---------------------|
| ComfyUI | Latest (2024.12+) |
| ComfyUI-WanVideo | Latest |
| PyTorch | 2.3+ (CUDA 12.1) |
| Python | 3.10-3.12 |

## License

Models from Wan-AI are subject to their license terms. Check HuggingFace model cards for details.

- Wan 2.2: Custom license (research/commercial with restrictions)
- UMT5: Apache 2.0
- VAE: Same as Wan 2.2

## Alternative Models

### Smaller Variants (if available)

| Model | Parameters | VRAM | Quality |
|-------|------------|------|---------|
| Wan 2.2 1.3B | 1.3B | 6 GB | Lower |
| Wan 2.2 5B | 5B | 10-12 GB | Standard |
| Wan 2.2 14B | 14B | 24 GB+ | Higher |

Note: Only 5B models currently widely available for ComfyUI.

## File Integrity

### SHA256 Checksums (verify after download)

```bash
# Verify downloads
sha256sum ComfyUI/models/unet/wan2.2_t2v_5B_fp16.safetensors
sha256sum ComfyUI/models/unet/wan2.2_ti2v_5B_fp16.safetensors
sha256sum ComfyUI/models/clip/umt5_xxl_fp8_e4m3fn_scaled.safetensors
sha256sum ComfyUI/models/vae/wan2.2_vae.safetensors
```

Check model cards on HuggingFace for official checksums.