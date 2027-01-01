# MotionMind AI - Workflow Documentation

## Overview

This document describes the ComfyUI workflows used by the MotionMind AI Video Generation Engine. Two workflows are provided for different generation modes.

## Workflow Files

| File | Type | Description |
|------|------|-------------|
| `workflows/wan22_5b_text_to_video_api.json` | Text-to-Video | Generates video from text prompt only |
| `workflows/wan22_5b_image_to_video_api.json` | Image-to-Video | Generates video from input image + text prompt |

---

## Text-to-Video Workflow

**File:** `workflows/wan22_5b_text_to_video_api.json`
**Model:** `wan2.2_t2v_5B_fp16.safetensors`
**Key Node:** `Wan22TextToVideoLatent`

### Node Graph

```
CLIPTextEncode (Positive Prompt) ──┐
                                   │
CLIPTextEncode (Negative Prompt) ──┤
                                   ├──→ KSampler ──→ VAEDecode ──→ CreateVideo ──→ SaveVideo
UNETLoader ──→ ModelSamplingSD3 ───┤
                                   │
CLIPLoader ────────────────────────┘
                                   │
VAELoader ─────────────────────────┘
                                   │
Wan22TextToVideoLatent ────────────┘
```

### Node Details

| Node ID | Class Type | Key Parameters |
|---------|------------|----------------|
| 3 | KSampler | seed, steps, cfg, sampler_name, scheduler, denoise |
| 6 | CLIPTextEncode | text (prompt), clip |
| 7 | CLIPTextEncode | text (negative_prompt), clip |
| 8 | VAEDecode | samples, vae |
| 37 | UNETLoader | unet_name: `wan2.2_t2v_5B_fp16.safetensors` |
| 38 | CLIPLoader | clip_name: `umt5_xxl_fp8_e4m3fn_scaled.safetensors`, type: "wan" |
| 39 | VAELoader | vae_name: `wan2.2_vae.safetensors` |
| 48 | ModelSamplingSD3 | shift: 8 |
| 55 | **Wan22TextToVideoLatent** | width, height, length, batch_size, vae |
| 57 | CreateVideo | fps |
| 58 | SaveVideo | filename_prefix |

### Configurable Parameters

| Parameter | Node | Input Field | Default |
|-----------|------|-------------|---------|
| prompt | 6 | text | - |
| negative_prompt | 7 | text | "" |
| steps | 3 | steps | 20 |
| cfg | 3 | cfg | 5.0 |
| seed | 3 | seed | random |
| sampler_name | 3 | sampler_name | "uni_pc" |
| scheduler | 3 | scheduler | "simple" |
| denoise | 3 | denoise | 1.0 |
| width | 55 | width | 1280 |
| height | 55 | height | 704 |
| length (frames) | 55 | length | calculated |
| fps | 57 | fps | 24 |

### Frame Count Rule

**Wan 2.2 requires frame count = 4n + 1**

The engine automatically validates this. Valid combinations at 24 FPS:
- 1 second → 25 frames
- 2 seconds → 49 frames
- 3 seconds → 73 frames
- 4 seconds → 97 frames
- 5 seconds → 121 frames

---

## Image-to-Video Workflow

**File:** `workflows/wan22_5b_image_to_video_api.json`
**Model:** `wan2.2_ti2v_5B_fp16.safetensors`
**Key Node:** `Wan22ImageToVideoLatent`

### Node Graph

```
CLIPTextEncode (Positive Prompt) ──┐
                                   │
CLIPTextEncode (Negative Prompt) ──┤
                                   ├──→ KSampler ──→ VAEDecode ──→ CreateVideo ──→ SaveVideo
UNETLoader ──→ ModelSamplingSD3 ───┤
                                   │
CLIPLoader ────────────────────────┘
                                   │
VAELoader ─────────────────────────┘
                                   │
Wan22ImageToVideoLatent ◀──────────┘
        ▲
        │
LoadImage (input_image.png)
```

### Key Difference from Text-to-Video

| Aspect | Text-to-Video | Image-to-Video |
|--------|---------------|----------------|
| Latent Node | `Wan22TextToVideoLatent` | `Wan22ImageToVideoLatent` |
| UNet Model | `wan2.2_t2v_5B_fp16.safetensors` | `wan2.2_ti2v_5B_fp16.safetensors` |
| Image Input | None | Required (LoadImage node) |
| Additional Node | None | LoadImage (node 60) |

### Image-to-Video Node Details

| Node ID | Class Type | Key Parameters |
|---------|------------|----------------|
| 3 | KSampler | seed, steps, cfg, sampler_name, scheduler, denoise |
| 6 | CLIPTextEncode | text (motion prompt), clip |
| 7 | CLIPTextEncode | text (negative_prompt), clip |
| 8 | VAEDecode | samples, vae |
| 37 | UNETLoader | unet_name: `wan2.2_ti2v_5B_fp16.safetensors` |
| 38 | CLIPLoader | clip_name: `umt5_xxl_fp8_e4m3fn_scaled.safetensors`, type: "wan" |
| 39 | VAELoader | vae_name: `wan2.2_vae.safetensors` |
| 48 | ModelSamplingSD3 | shift: 8 |
| 55 | **Wan22ImageToVideoLatent** | width, height, length, batch_size, vae, **image** |
| 57 | CreateVideo | fps |
| 58 | SaveVideo | filename_prefix |
| **60** | **LoadImage** | **image: "input_image.png"** |

### Image Input Handling

The engine automatically:
1. Uploads the input image to ComfyUI via `/upload/image`
2. Updates the LoadImage node (node 60) with the uploaded filename
3. Connects the image to the Wan22ImageToVideoLatent node

### Configurable Parameters (Additional)

| Parameter | Node | Input Field |
|-----------|------|-------------|
| image_path | 60 | image (uploaded filename) |

---

## Model Requirements

### Shared Models (Both Workflows)
| Model | Path | Size |
|-------|------|------|
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | `ComfyUI/models/clip/` | ~2 GB |
| `wan2.2_vae.safetensors` | `ComfyUI/models/vae/` | ~400 MB |

### Text-to-Video Specific
| Model | Path | Size |
|-------|------|------|
| `wan2.2_t2v_5B_fp16.safetensors` | `ComfyUI/models/unet/` | ~10 GB |

### Image-to-Video Specific
| Model | Path | Size |
|-------|------|------|
| `wan2.2_ti2v_5B_fp16.safetensors` | `ComfyUI/models/unet/` | ~10 GB |

---

## ComfyUI Custom Nodes Required

| Node | Source |
|------|--------|
| `Wan22TextToVideoLatent` | ComfyUI-WanVideo |
| `Wan22ImageToVideoLatent` | ComfyUI-WanVideo |
| `ModelSamplingSD3` | ComfyUI-WanVideo (or core) |

Install via ComfyUI Manager:
1. Open ComfyUI → Manager
2. Search "WanVideo"
3. Install "ComfyUI-WanVideo" by kijai

---

## Workflow Validation

The engine validates workflows on startup:

```python
engine.validate_workflow(WorkflowType.TEXT_TO_VIDEO)   # Returns True/False
engine.validate_workflow(WorkflowType.IMAGE_TO_VIDEO)  # Returns True/False
```

Validation checks:
- All required nodes present
- Node types match expected
- Connections are valid
- Model files referenced exist

---

## Known Issues

1. **Text-to-Video filename mismatch**: The file `wan22_5b_text_to_video_api.json` correctly uses `Wan22TextToVideoLatent` but the original file used `Wan22ImageToVideoLatent`. This has been fixed.

2. **Frame count validation**: The engine enforces 4n+1 rule. Invalid duration/fps combinations will raise `ConfigurationError`.

3. **Image-to-Video LoadImage node**: Requires the image to be uploaded to ComfyUI first. The engine handles this automatically via `client.upload_image()`.

---

## Compatibility

| ComfyUI Version | WanVideo Version | Status |
|-----------------|------------------|--------|
| Latest (2024.12+) | Latest | ✅ Tested |
| 2024.10+ | Latest | ✅ Compatible |

---

## Customizing Workflows

To modify workflows:
1. Open in ComfyUI
2. Make changes
3. Save as API format (Menu → Save → Save API Format)
4. Copy to `workflows/` directory
5. Update `WORKFLOW_REQUIREMENTS` in `motionmind/workflow.py` if new node types added