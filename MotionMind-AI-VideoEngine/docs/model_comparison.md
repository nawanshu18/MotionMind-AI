# Model Comparison — Local Video Generation Models

**Phase 3 status:** Research complete. Recommendation confirmed based on Phase 2 hardware.
**Development strategy:** Option C — build the full engine on the laptop, verify with GPU access at demo time.

---

## Your Hardware (from Phase 2)

| Component | Value |
|---|---|
| GPU | Intel Iris Xe Graphics (integrated, no CUDA) |
| VRAM | 2 GB shared |
| RAM | 15.69 GB |
| Disk free | 6.14 GB |
| CUDA | Not available |

**Implication:** No local model will run on your current machine. The engine is built and tested with mocks on your laptop. GPU access (Colab, teammate's machine, or demo machine) is needed for real generation runs.

---

## Candidate Models — Detailed Research

### 1. Wan 2.2 — T2V-A14B / I2V-A14B (14B MoE, full)

**Developer:** Alibaba Tongyi (Wan-Video team)
**Released:** July 2025
**Licence:** Apache 2.0 — commercial use allowed with no restrictions
**Architecture:** Mixture-of-Experts (MoE) diffusion transformer

| Property | Value |
|---|---|
| Model size | ~14B parameters (A14B = MoE variant) |
| VRAM minimum | 80 GB (single-GPU, no offload) |
| VRAM with offload | ~24 GB (with `--offload_model True`) |
| RAM | 32+ GB recommended |
| Download size | ~25 GB |
| Max resolution | 1280×720 (720p) at 24 fps |
| ComfyUI support | ✅ Native (integrated Jul 2025) + WanVideoWrapper |
| T2V support | ✅ |
| I2V support | ✅ |

**Assessment:** The flagship model. Requires a high-end GPU even with offloading. Not suitable for an 8 GB or 16 GB consumer GPU. Demo machines with a 24 GB card (RTX 3090/4090) can run it with offload enabled. **Not recommended for this project** given likely demo hardware.

---

### 2. Wan 2.2 — TI2V-5B (5B, combined T2V + I2V)

**Developer:** Alibaba Tongyi
**Released:** July 2025
**Licence:** Apache 2.0 — commercial use allowed
**Architecture:** Standard diffusion transformer with high-compression VAE (16×16×4)

| Property | Value |
|---|---|
| Model size | ~5B parameters |
| VRAM minimum | ~12 GB (RTX 3080 class) |
| VRAM with offload | ~8 GB possible with block swap |
| RAM | 16 GB recommended |
| Download size | ~10 GB |
| Max resolution | 1280×720 (720p) at 24 fps |
| ComfyUI support | ✅ Native + WanVideoWrapper |
| T2V support | ✅ (combined TI2V model) |
| I2V support | ✅ (same model, image conditioning) |
| Speed | Described as "one of the fastest 720P@24fps models" |

**Assessment:** The best balance of quality, size, and hardware requirement in the Wan 2.2 family. A single model handles both T2V and I2V. Works on a RTX 3080 (10–12 GB VRAM). ComfyUI natively integrated. Apache 2.0. **Primary recommendation for this project.**

---

### 3. Wan 2.1 — T2V-1.3B (1.3B, consumer-grade)

**Developer:** Alibaba Tongyi
**Released:** February 2025
**Licence:** Apache 2.0 — commercial use allowed

| Property | Value |
|---|---|
| Model size | 1.3B parameters |
| VRAM minimum | **8.19 GB** (confirmed by Hugging Face model card) |
| RAM | 16 GB |
| Download size | ~2.5 GB |
| Max resolution | 832×480 (480p, 720p unstable) |
| FPS | 16 |
| Generation speed | ~4 min per 5s clip on RTX 4090 (no optimisation) |
| ComfyUI support | ✅ Native + WanVideoWrapper |
| T2V support | ✅ |
| I2V support | ❌ (T2V-only variant; separate I2V-14B model needed) |

**Assessment:** The most accessible model in the Wan family. Runs on 8 GB VRAM — an RTX 3070, 3080, 4060 Ti, or any card with 8+ GB. The T2V-1.3B does not include image-to-video; the I2V model is 14B only. Quality is lower than 2.2-TI2V-5B but fully usable for a college demo. **Strong secondary recommendation — lowest GPU barrier.**

---

### 4. LTX-Video (LTX-2.3, 22B)

**Developer:** Lightricks
**Released:** Current as of late 2025 (LTX-2.3)
**Licence:** LTX-Video Community Licence — **non-commercial and research use only**. Commercial use requires a separate licence from Lightricks.

| Property | Value |
|---|---|
| Model size | ~22B parameters (LTX-2.3 full) |
| VRAM minimum | **32 GB+** (LTX-2.3 full per GitHub README) |
| Download size | Large (multiple files: checkpoint + upscalers + LoRAs + Gemma text encoder) |
| ComfyUI support | ✅ Official ComfyUI-LTXVideo nodes |
| T2V support | ✅ |
| I2V support | ✅ |
| Speed | Fast (designed for real-time preview at smaller scale) |

**Important corrections from Phase 1 doc:** LTX-Video has grown substantially. LTX-2.3 is a 22B model requiring 32 GB+ VRAM according to the official GitHub. The earlier LTX-Video 0.9 (2B) is now deprecated. The new version is not the lightweight option it once appeared to be.

**Assessment:** Licence restricts commercial use — only appropriate for a non-commercial college project. VRAM requirement (32 GB+) is higher than Wan 2.2 TI2V-5B. **Not recommended** for this project.

---

### 5. CogVideoX-5B

**Developer:** Zhipu AI (THUDM)
**Licence:** Apache 2.0 — commercial use allowed

| Property | Value |
|---|---|
| Model size | ~5B parameters |
| VRAM minimum | ~12–14 GB (BF16) |
| Max resolution | 720×480 |
| FPS | 8 (low; noticeable motion choppiness) |
| ComfyUI support | ✅ |

**Assessment:** 8 FPS output is a significant drawback for a video generation demo. Wan 2.2 TI2V-5B has similar VRAM requirements, higher resolution, and 24 FPS. **Not recommended** when Wan 2.2 TI2V-5B is available.

---

### 6. AnimateDiff + SDXL

**Licence:** CreativeML Open RAIL-M — conditional commercial use (must review per checkpoint)

**Assessment:** This was listed as a fallback. Given that Wan 2.1 T2V-1.3B requires only 8.19 GB VRAM and is Apache 2.0, AnimateDiff is not needed. **Dropped from active consideration.**

---

## Final Comparison Table

| Model | VRAM | Licence | T2V | I2V | FPS | Resolution | Recommended |
|---|---|---|---|---|---|---|---|
| **Wan 2.2 TI2V-5B** | ~8–12 GB | Apache 2.0 ✅ | ✅ | ✅ | 24 | 720p | ⭐ Primary |
| **Wan 2.1 T2V-1.3B** | ~8.19 GB | Apache 2.0 ✅ | ✅ | ❌ | 16 | 480p | ⭐ Secondary |
| Wan 2.2 A14B | ~24 GB+ | Apache 2.0 ✅ | ✅ | ✅ | 24 | 720p | ❌ Too large |
| LTX-Video 2.3 | ~32 GB+ | Non-commercial ⚠️ | ✅ | ✅ | Fast | 720p | ❌ Wrong licence + too large |
| CogVideoX-5B | ~12–14 GB | Apache 2.0 ✅ | ✅ | ❌ | 8 | 480p | ❌ Low FPS |
| AnimateDiff | ~8–12 GB | RAIL-M ⚠️ | ✅ | ❌ | varies | 1024px | ❌ Superseded |

---

## Recommendation

The research recommendation is Wan 2.2 TI2V-5B, but the engine's active
configuration remains Wan 2.1 T2V-1.3B until live ComfyUI testing is completed.

### Primary — Wan 2.2 TI2V-5B

Use this if the demo machine has **≥10 GB VRAM** (RTX 3080 or better).

- Single model for both text-to-video and image-to-video
- 720p at 24 FPS — best visual quality of accessible options
- Apache 2.0 — no licence concerns for college or future commercial use
- Native ComfyUI integration as of July 2025
- Download size ~10 GB (one-time, on the GPU machine only)

ComfyUI workflow nodes: native (no custom nodes needed) or WanVideoWrapper for advanced features.

### Secondary / Fallback — Wan 2.1 T2V-1.3B

Use this if the demo machine has exactly **8 GB VRAM**.

- Confirmed runs on 8.19 GB VRAM (official model card)
- Apache 2.0
- 480p at 16 FPS — lower quality but functional
- No image-to-video: image-to-video scenes must either be skipped or routed to the TI2V-5B on a better machine
- Download size ~2.5 GB
- ComfyUI natively supported

---

## ComfyUI Integration

Both recommended models are natively integrated into ComfyUI core (no custom nodes required for basic use). The WanVideoWrapper custom node provides additional optimisation features (block swapping, FP8 quantisation, torch.compile) that can reduce VRAM usage.

| Model | Native ComfyUI | WanVideoWrapper |
|---|---|---|
| Wan 2.2 TI2V-5B | ✅ | ✅ |
| Wan 2.1 T2V-1.3B | ✅ | ✅ |

---

## Workflow Strategy for This Project (Option C)

Because the development machine has no local GPU, engine behavior is covered
by mocks and the provided workflows have structural checks only. The project
contains separate Wan 2.1 T2V/I2V and Wan 2.2 TI2V-5B T2V/I2V workflows.
Wan 2.1 T2V-1.3B remains the active model; Wan 2.2 is not automatically
selected. Structural validation does not establish live ComfyUI compatibility.
When GPU access is available:

1. Install ComfyUI on the GPU machine.
2. Download the approved model (TI2V-5B or T2V-1.3B) onto that machine.
3. Set `COMFYUI_BASE_URL` in `.env` to point at that machine.
4. Confirm the model component files and required ComfyUI nodes are installed.
5. Test the matching workflow against that live ComfyUI instance.

Real inference and successful MP4 output remain unverified.

---

## Model Download Instructions (Phase 6 — do not run yet)

These commands are recorded here for Phase 6. **Do not run them on your laptop — they download large files to the GPU machine only.**

```bash
# Wan 2.2 TI2V-5B (primary, ~10 GB)
huggingface-cli download Wan-AI/Wan2.2-TI2V-5B --local-dir ./ComfyUI/models/diffusion_models/Wan2.2-TI2V-5B

# Wan 2.1 T2V-1.3B (fallback, ~2.5 GB)
huggingface-cli download Wan-AI/Wan2.1-T2V-1.3B --local-dir ./ComfyUI/models/diffusion_models/Wan2.1-T2V-1.3B
```

Both models also require:
- A T5 text encoder (~5 GB, shared between Wan models)
- A VAE model (~300 MB)

Full download instructions will be written in Phase 6 after ComfyUI is set up.
