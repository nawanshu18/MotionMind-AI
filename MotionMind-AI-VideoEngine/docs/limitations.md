# Known Limitations and Unverified Functionality

This document states honestly what is implemented and tested, what is
implemented but not yet run against real hardware, and what is not in scope.

---

## Hardware constraint

The development machine (Intel i5-12500H, Intel Iris Xe integrated GPU) has no
CUDA-capable GPU. Every component that requires actual video generation —
ComfyUI submission, model inference, file download, FFprobe on a real .mp4 —
has not been exercised against real hardware during development.

The Wan 2.1 and Wan 2.2 workflow JSON files have been checked locally for
structure, required inputs, parameter injection, and model component
filenames. These checks do **not** establish compatibility with a live
ComfyUI installation. Real inference and MP4 output remain unverified.

All such paths are covered by:
- Unit tests with mocked HTTP clients and mocked file I/O
- Dry-run mode (DRY_RUN=true in .env) which exercises the full pipeline
  logic with a mock result instead of contacting ComfyUI

When GPU access is available, running the following confirms real generation:
```powershell
python scripts/comfyui_check.py
python scripts/test_text_to_video.py --prompt "Your scene"
python scripts/test_multi_scene.py
```

---

## What is fully implemented and unit-tested

| Component | Coverage | Notes |
|---|---|---|
| Pydantic input/output models | 98% | All validation rules tested |
| WorkflowManager | 92% | Real workflow files loaded and parameterised |
| ComfyUIClient (logic paths) | 64% | All error branches mocked; streaming/download not exercised |
| ComfyUIConnection | 73% | Connection/timeout/parse errors tested |
| QueueManager | 62% | Poll loop, timeout, error branches tested |
| HistoryManager | 92% | Video output parsing and error detection tested |
| GenerationManager | 88% | Submit, retry, timeout, no-output-files paths tested |
| TextToVideoGenerator | 100% | Full pipeline mocked end-to-end |
| ImageToVideoGenerator | 84% | Full pipeline mocked; upload error path tested |
| MultiSceneGenerator | 100% | Sequential loop, failure isolation, ID stamping tested |
| OutputManager (FFprobe parsing) | 80% | JSON parsing for all field types tested |
| VideoEngine (dry-run + error paths) | 69% | Live generation path not exercised |
| Configuration | 88% | Settings load, empty-string handling tested |

---

## What requires GPU access to verify

| Functionality | Reason |
|---|---|
| ComfyUI workflow submission | Requires ComfyUI running with model loaded |
| Queue polling on real jobs | Requires submitted job in ComfyUI queue |
| Video file download via /view | Requires completed generation |
| FFprobe on a real .mp4 | Requires a real generated video file |
| Actual generation quality | Model-dependent, cannot be mocked |
| Generation timing | GPU-dependent, cannot be estimated without hardware |
| VHS_VideoCombine node | Requires ComfyUI-VideoHelperSuite custom node |
| Wan model loading and filename availability | Requires model weights installed in ComfyUI |
| Real inference and MP4 output | Requires live ComfyUI, compatible nodes, model weights, and GPU |

---

## ComfyUI custom node dependency

The workflow JSON files use `VHS_VideoCombine` for MP4 output. This node
comes from the **ComfyUI-VideoHelperSuite** custom node package.

If it is not installed on the GPU machine, install it via ComfyUI Manager:
1. Open ComfyUI in browser
2. Click Manager → Install Custom Nodes
3. Search "VideoHelperSuite" → Install
4. Restart ComfyUI

Alternatively, replace `VHS_VideoCombine` with `SaveAnimatedWEBP` (built-in)
and update the WorkflowManager's video output node detection accordingly.

---

## Image-to-video model limitation and active model status

**Active model (as of audit):** `wan21_t2v_1b3` — Wan 2.1 T2V-1.3B.

This model supports **text-to-video only**. `supports_i2v = False`. Calling
`generate_video_from_image()` when this model is active will raise a
`RuntimeError` from `WorkflowManager.get_default_i2v_workflow()` because no
I2V workflow is configured. The engine catches this and returns a `FAILED`
result — it does not silently succeed.

The I2V workflow file (`wan21_i2v_480p_832x480.json`) that exists in
`workflows/` targets the **Wan 2.1 I2V-480P-14B model**, which requires
~16 GB VRAM. It is not usable with the 1.3B T2V model.

**To enable image-to-video** you need one of:
- A GPU with ≥16 GB VRAM + `wan2.1_i2v_480p_14B_fp16.safetensors` (and manually
  set `workflow_name="wan21_i2v_480p_832x480"` in the call), or
- A GPU with sufficient VRAM + Wan 2.2 TI2V-5B model weights + the provided
  Wan 2.2 I2V workflow (select it explicitly while Wan 2.1 remains active).

**Wan 2.2 TI2V-5B** has dedicated T2V and I2V workflow files and separate
model defaults in `model_config.py`. The configured active model remains
`wan21_t2v_1b3`; Wan 2.2 workflows can be selected explicitly by filename.
Their structure is tested, but live ComfyUI compatibility, inference, and MP4
output have not been verified.

---

## ComfyUI network security

When making ComfyUI accessible from another machine on a local network,
start it with a specific local IP rather than binding to all interfaces:

```bash
# Bind to specific LAN IP only — not the public internet
python main.py --listen 192.168.x.x --port 8188
```

Do **not** use `--listen 0.0.0.0` without a firewall rule restricting access
to trusted IP addresses. ComfyUI has no built-in authentication. Binding to
all interfaces on a machine reachable from the internet exposes the full
ComfyUI API — including arbitrary workflow execution — to anyone who can
reach that port. For a college demo on a private LAN this is lower risk, but
it is not safe practice in general.

---

## Out of scope (other team members)

| Feature | Owner |
|---|---|
| Video merging, transitions, final composition | Jayesh |
| Audio, voiceover, music | Jayesh |
| Prompt enhancement, LLM integration | Mukta |
| Scene segmentation from natural language | Mukta |
| Main FastAPI backend, REST API | Nawanshu |
| Authentication, database, job persistence | Nawanshu |
| Frontend UI, dashboard, preview | Tanuja |

---

## Performance notes (estimates only — not measured on this hardware)

These figures are derived from published community benchmarks, not measured
on this project's hardware. Treat them as rough planning estimates only.

| Model | GPU | Resolution | Estimate per 5s clip | Source |
|---|---|---|---|---|
| Wan 2.1 T2V-1.3B | RTX 4090 (24 GB) | 832×480 | ~4 min | Official model card |
| Wan 2.1 T2V-1.3B | RTX 3080 (10 GB) | 832×480 | ~8–15 min | Community reports |
| Wan 2.2 TI2V-5B | Unknown | Unknown | Not measured | No real test run |

Real performance depends on ComfyUI optimisation settings (block swap, FP8
quantisation, torch.compile), VRAM available, and GPU generation.

`COMFYUI_TIMEOUT` in `.env` defaults to 600s (10 minutes). Set it to at
least 900s for slower GPUs or longer clips.
