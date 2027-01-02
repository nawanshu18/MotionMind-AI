# Models

This directory contains model documentation and configuration only.

**Model weight files (.safetensors, .ckpt, .pt, .pth, .bin, .gguf) are NOT stored here and are excluded by .gitignore.**

Model weights must be downloaded separately and placed in ComfyUI's model directory, not in this project.

---

## Why Weights Are Not Stored Here

1. Model files are extremely large (2–25 GB each)
2. Git is not designed for large binary files
3. ComfyUI manages its own model directory
4. Different team members may use different hardware and models

---

## Where to Place Model Weights

Place downloaded model weights in ComfyUI's model directories:

```
ComfyUI/
└── models/
    ├── checkpoints/       ← Main model checkpoints
    ├── vae/               ← VAE models
    ├── clip/              ← CLIP text encoders
    ├── unet/              ← UNet / diffusion models
    └── diffusion_models/  ← Alternative location for some models
```

The exact subdirectory depends on the model. See `docs/model_comparison.md` for per-model instructions.

---

## Model Download Instructions (Phase 6)

Model download instructions will be added here in Phase 6, after:
1. Hardware check confirms available VRAM (Phase 2)
2. Model is selected and approved (Phase 3)
3. Download source is confirmed (Hugging Face or official release)

**Do not download model weights until Phase 3 approval.**

---

## Selected Model (TBD — Phase 3)

| Field | Value |
|---|---|
| Model | TBD after hardware check |
| Version | TBD |
| Download source | TBD |
| File size | TBD |
| VRAM required | TBD |
| ComfyUI directory | TBD |
| Licence | TBD |

---

## Model Comparison

See `docs/model_comparison.md` for a full comparison of candidate models including VRAM requirements, licences, and ComfyUI compatibility.
