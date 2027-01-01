# MotionMind AI - Workflow Documentation

## Overview

This document describes the ComfyUI workflows used by the MotionMind AI Video Generation Engine. Each workflow type has specific node requirements, model dependencies, and parameter mappings.

## Workflow Types

### 1. Text-to-Video (`text_to_video`)

**Purpose**: Generate video from text prompt only.

**Required Models**:
- `wan2.2_t2v_5B_fp16.safetensors` - Text-to-Video diffusion model
- `umt5_xxl_fp8_e4m3fn_scaled.safetensors` - UMT5 text encoder
- `wan2.2_vae.safetensors` - VAE decoder

**Key Node**: `Wan22TextToVideoLatent`

**Workflow Structure**:
```
CLIPTextEncode (positive) ──┐
                            │
CLIPTextEncode (negative) ──┤
                            ├──→ KSampler ──→ VAEDecode ──→ CreateVideo ──→ SaveVideo
UNETLoader ──→ ModelSamplingSD3 ──┤           │
                            │           │
CLIPLoader ─────────────────┘           │
                                        │
VAELoader ──────────────────────────────┘
                                        │
Wan22TextToVideoLatent ────────────────┘
```

**Node Configuration**:

| Node ID | Class Type | Key Inputs |
|---------|------------|------------|
| sampler | KSampler | seed, steps, cfg, sampler_name, scheduler, denoise, model, positive, negative, latent_image |
| pos_prompt | CLIPTextEncode | text, clip |
| neg_prompt | CLIPTextEncode | text, clip |
| unet | UNETLoader | unet_name, weight_dtype |
| clip | CLIPLoader | clip_name, type="wan", device |
| vae | VAELoader | vae_name |
| latent | Wan22TextToVideoLatent | width, height, length, batch_size, vae |
| decode | VAEDecode | samples, vae |
| video | CreateVideo | fps, images |
| save | SaveVideo | filename_prefix, video |

**Parameter Mapping** (from VideoConfig):

| Config Param | Workflow Node | Input Field |
|-------------|---------------|-------------|
| prompt | pos_prompt | text |
| negative_prompt | neg_prompt | text |
| steps | sampler | steps |
| cfg | sampler | cfg |
| seed | sampler | seed |
| sampler_name | sampler | sampler_name |
| scheduler | sampler | scheduler |
| denoise | sampler | denoise |
| width | latent | width |
| height | latent | height |
| frame_count | latent | length |
| fps | video | fps |

**Frame Count Rule**: Wan 2.2 requires `length = 4n + 1` (e.g., 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53, 57, 61, 65, 69, 73, 77, 81, 85, 89, 93, 97, 101, 105, 109, 113, 117, 121...)

At 24 FPS: 121 frames = 5.04 seconds

---

### 2. Image-to-Video (`image_to_video`)

**Purpose**: Generate video from input image + text prompt.

**Required Models**:
- `wan2.2_ti2v_5B_fp16.safetensors` - Text+Image-to-Video diffusion model
- `umt5_xxl_fp8_e4m3fn_scaled.safetensors` - UMT5 text encoder
- `wan2.2_vae.safetensors` - VAE decoder

**Key Node**: `Wan22ImageToVideoLatent`

**Workflow Structure**:
```
CLIPTextEncode (positive) ──┐
                            │
CLIPTextEncode (negative) ──┤
                            ├──→ KSampler ──→ VAEDecode ──→ CreateVideo ──→ SaveVideo
UNETLoader ──→ ModelSamplingSD3 ──┤           │
                            │           │
CLIPLoader ─────────────────┘           │
                                        │
VAELoader ──────────────────────────────┘
                                        │
Wan22ImageToVideoLatent ────────────────┘
                    ▲
                    │
            (requires image input)
            LoadImage / ImageEncode
```

**Critical Difference from Text-to-Video**:
- Uses `Wan22ImageToVideoLatent` instead of `Wan22TextToVideoLatent`
- Requires an **image input** (LoadImage node or similar)
- Uses `wan2.2_ti2v_5B_fp16.safetensors` (ti2v = text + image to video)

**Current Issue**: The workflow `wan22_5b_text_to_video_api.json` uses `Wan22ImageToVideoLatent` but **lacks an image input node**. This means:
1. The filename is misleading (says "text_to_video" but is actually "image_to_video")
2. The workflow will fail at runtime without an input image
3. Need to add `LoadImage` node and connect to `Wan22ImageToVideoLatent`

**Node Configuration**:

| Node ID | Class Type | Key Inputs |
|---------|------------|------------|
| sampler | KSampler | seed, steps, cfg, sampler_name, scheduler, denoise, model, positive, negative, latent_image |
| pos_prompt | CLIPTextEncode | text, clip |
| neg_prompt | CLIPTextEncode | text, clip |
| unet | UNETLoader | unet_name="wan2.2_ti2v_5B_fp16.safetensors", weight_dtype |
| clip | CLIPLoader | clip_name, type="wan", device |
| vae | VAELoader | vae_name |
| latent | Wan22ImageToVideoLatent | width, height, length, batch_size, vae, **image** |
| decode | VAEDecode | samples, vae |
| video | CreateVideo | fps, images |
| save | SaveVideo | filename_prefix, video |
| load_image | LoadImage | image (uploaded filename) |

**Additional Parameter**:

| Config Param | Workflow Node | Input Field |
|-------------|---------------|-------------|
| input_image | load_image | image |

---

### 3. Text-to-Image (`text_to_image`)

**Purpose**: Generate still images from text prompt.

**Required Models**:
- Can use same models as video (Wan 2.2 supports both)
- `wan2.2_ti2v_5B_fp16.safetensors` or `wan2.2_t2v_5B_fp16.safetensors`
- `umt5_xxl_fp8_e4m3fn_scaled.safetensors`
- `wan2.2_vae.safetensors`

**Key Node**: `EmptyLatentImage` (standard latent for images)

**Workflow Structure**:
```
CLIPTextEncode (positive) ──┐
                            │
CLIPTextEncode (negative) ──┤
                            ├──→ KSampler ──→ VAEDecode ──→ SaveImage
UNETLoader ──→ ModelSamplingSD3 ──┤
                            │
CLIPLoader ─────────────────┘
                                        │
VAELoader ──────────────────────────────┘
                                        │
EmptyLatentImage ───────────────────────┘
```

**Node Configuration**:

| Node ID | Class Type | Key Inputs |
|---------|------------|------------|
| sampler | KSampler | seed, steps, cfg, sampler_name, scheduler, denoise, model, positive, negative, latent_image |
| pos_prompt | CLIPTextEncode | text, clip |
| neg_prompt | CLIPTextEncode | text, clip |
| unet | UNETLoader | unet_name, weight_dtype |
| clip | CLIPLoader | clip_name, type="wan", device |
| vae | VAELoader | vae_name |
| latent | EmptyLatentImage | width, height, batch_size |
| decode | VAEDecode | samples, vae |
| save | SaveImage | filename_prefix, images |

**Parameter Mapping** (from ImageConfig):

| Config Param | Workflow Node | Input Field |
|-------------|---------------|-------------|
| prompt | pos_prompt | text |
| negative_prompt | neg_prompt | text |
| steps | sampler | steps |
| cfg | sampler | cfg |
| seed | sampler | seed |
| sampler_name | sampler | sampler_name |
| scheduler | sampler | scheduler |
| denoise | sampler | denoise |
| width | latent | width |
| height | latent | height |
| batch_size | latent | batch_size |

---

## Existing Workflow Analysis

### `wan22_5b_text_to_video_api.json`

**Current State**: **Image-to-Video workflow misnamed as Text-to-Video**

**Nodes Found** (11 total):
| ID | Class Type | Purpose |
|----|------------|---------|
| 3 | KSampler | Main sampling |
| 6 | CLIPTextEncode | Positive prompt |
| 7 | CLIPTextEncode | Negative prompt |
| 8 | VAEDecode | Latent to pixels |
| 37 | UNETLoader | Loads `wan2.2_ti2v_5B_fp16.safetensors` |
| 38 | CLIPLoader | Loads `umt5_xxl_fp8_e4m3fn_scaled.safetensors` |
| 39 | VAELoader | Loads `wan2.2_vae.safetensors` |
| 48 | ModelSamplingSD3 | Shift=8 |
| 55 | **Wan22ImageToVideoLatent** | **← Image-to-Video latent** |
| 57 | CreateVideo | Video creation |
| 58 | SaveVideo | Video saving |

**Issues**:
1. ❌ Uses `Wan22ImageToVideoLatent` (requires image input)
2. ❌ No `LoadImage` node present
3. ❌ No connection from image to latent node
4. ❌ Filename suggests text-to-video but is image-to-video

**Required Fix**: Add `LoadImage` node and connect to node 55's image input.

---

## Creating New Workflows

### In ComfyUI:

1. Build workflow visually
2. Test generation
3. Export: Menu → Save (API Format)
4. Save as `.json` in `workflows/`

### Naming Convention:

| Type | Pattern | Example |
|------|---------|---------|
| Text-to-Video | `*_t2v_*.json` | `wan22_t2v_5b.json` |
| Image-to-Video | `*_i2v_*.json` or `*_ti2v_*.json` | `wan22_i2v_5b.json` |
| Text-to-Image | `*_t2i_*.json` | `wan22_t2i.json` |

### Validation Checklist:

- [ ] All required node types present
- [ ] Node connections valid (no missing references)
- [ ] Model names match available files
- [ ] Latent node matches workflow type (t2v/i2v/t2i)
- [ ] Image input node present for i2v
- [ ] Frame count follows 4n+1 rule (video)
- [ ] SaveVideo/SaveImage output configured
- [ ] Tested in ComfyUI before adding to engine

---

## Model File Locations

**ComfyUI Models Directory** (not project `models/`):
```
ComfyUI/
├── models/
│   ├── unet/
│   │   ├── wan2.2_t2v_5B_fp16.safetensors
│   │   └── wan2.2_ti2v_5B_fp16.safetensors
│   ├── clip/
│   │   └── umt5_xxl_fp8_e4m3fn_scaled.safetensors
│   └── vae/
│       └── wan2.2_vae.safetensors
```

**Downloading Models**:
- HuggingFace: `Wan-AI/Wan2.2-T2V-5B`, `Wan-AI/Wan2.2-TI2V-5B`
- Place in appropriate ComfyUI model subdirectories

---

## Parameter Reference

### Sampling Parameters

| Parameter | Range | Default | Description |
|-----------|-------|---------|-------------|
| steps | 1-100 | 20 | Denoising steps |
| cfg | 1.0-20.0 | 5.0/7.0 | Classifier-free guidance |
| sampler_name | enum | uni_pc | uni_pc, euler, euler_ancestral, dpmpp_2m, dpmpp_sde, ddim |
| scheduler | enum | simple | simple, normal, karras, exponential, sgm_uniform |
| denoise | 0.0-1.0 | 1.0 | Denoising strength |

### Video Parameters

| Parameter | Range | Default | Description |
|-----------|-------|---------|-------------|
| duration | >0 | 5.0 | Seconds |
| fps | >0 | 24 | Frames per second |
| width | >0 | 1280 | Output width |
| height | >0 | 704 | Output height |

### Image Parameters

| Parameter | Range | Default | Description |
|-----------|-------|---------|-------------|
| width | >0 | 1024 | Output width |
| height | >0 | 1024 | Output height |
| batch_size | 1-4 | 1 | Images per generation |

---

## Troubleshooting

### "Missing node: Wan22TextToVideoLatent"
- Workflow is for wrong type
- Check `WORKFLOW_REQUIREMENTS` in `workflow.py`

### "Frame count must follow 4n+1 rule"
- Adjust duration or FPS
- Valid: 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53, 57, 61, 65, 69, 73, 77, 81, 85, 89, 93, 97, 101, 105, 109, 113, 117, 121 frames

### "Model not found: wan2.2_t2v_5B_fp16.safetensors"
- Download model to ComfyUI `models/unet/`
- Restart ComfyUI

### "Invalid connection" in workflow validation
- Check node IDs in workflow JSON
- Ensure all `[node_id, output_index]` references exist

### Generation fails with CUDA OOM
- Reduce resolution (1280x704 → 896x512)
- Reduce batch_size
- Use CPU offloading in ComfyUI settings