# MotionMind AI - Known Limitations

## Overview

This document lists known limitations, issues, and areas for future improvement in the MotionMind AI Video Generation Engine. Items are categorized by severity and component.

---

## Critical Issues (Blockers)

### 1. Workflow File Mismatch
**File**: `workflows/wan22_5b_text_to_video_api.json`
**Severity**: Critical
**Status**: Unresolved

**Problem**: The workflow file is named "text_to_video" but uses `Wan22ImageToVideoLatent` node (node 55), which requires an input image. This makes it an **image-to-video** workflow, not text-to-video.

**Impact**:
- Text-to-video generation will fail at runtime
- Engine loads this workflow for `TEXT_TO_VIDEO` type
- No image input node exists in workflow

**Required Fix**:
1. Create proper text-to-video workflow using `Wan22TextToVideoLatent` with `wan2.2_t2v_5B_fp16.safetensors`
2. Or add `LoadImage` node and connect to `Wan22ImageToVideoLatent` for image-to-video
3. Rename file to match actual type

---

## High Priority Issues

### 2. No Local GPU Testing
**Severity**: High
**Status**: Known

**Problem**: All generation testing was done via ComfyUI Cloud (credits exhausted). No local generation has been verified on the target hardware (Intel Iris Xe integrated graphics).

**Impact**:
- Cannot confirm local inference works
- Performance unknown
- Memory requirements unknown
- May not work at all on integrated graphics

**Required**: Test with ComfyUI running locally (CPU mode) or acquire GPU access.

### 3. Image-to-Video Workflow Incomplete
**Severity**: High
**Status**: Unresolved

**Problem**: The image-to-video workflow (`wan22_5b_text_to_video_api.json`) lacks:
- `LoadImage` node for input image
- Connection from LoadImage to `Wan22ImageToVideoLatent`
- Proper handling of uploaded image filename

**Required**: Add image input handling to workflow or create new workflow.

### 4. FastAPI Not Installed by Default
**Severity**: High
**Status**: Documented

**Problem**: API server requires `pip install fastapi uvicorn pydantic` which fails in restricted network environments.

**Impact**: Backend integration via REST API unavailable without manual installation.

**Workaround**: Use Python API directly (`GenerationEngine` class).

---

## Medium Priority Issues

### 5. Frame Count Validation Strictness
**Component**: `config.py` - `VideoConfig.validate()`
**Severity**: Medium
**Status**: Working as designed but limiting

**Problem**: Wan 2.2 requires frame count = 4n + 1. This restricts valid duration/fps combinations.

**Valid Combinations at 24 FPS**:
| Duration | Frames | Valid |
|----------|--------|-------|
| 0.17s | 5 | ✓ |
| 0.33s | 9 | ✓ |
| 0.5s | 13 | ✓ |
| 1.0s | 25 | ✓ |
| 2.0s | 49 | ✓ |
| 3.0s | 73 | ✓ |
| 4.0s | 97 | ✓ |
| 5.0s | 121 | ✓ |
| 5.5s | 133 | ✗ |

**Workaround**: Engine validates and rejects invalid combinations with helpful error message listing valid frame counts.

### 6. No Progress Callbacks During Generation
**Component**: `engine.py` - `GenerationEngine`
**Severity**: Medium
**Status**: Partial

**Problem**: Job status only updates at major transitions (PENDING → QUEUED → RUNNING → COMPLETED). No progress percentage during sampling.

**Enhancement**: Add ComfyUI progress API integration (`/progress` endpoint) for real-time progress.

### 7. Single Concurrent Job per Engine
**Component**: `engine.py` - `GenerationEngine`
**Severity**: Medium
**Status**: By design

**Problem**: Engine uses single `WorkflowManager` instance. Concurrent generations of different types may conflict.

**Workaround**: Create separate `GenerationEngine` instances per concurrent job, or implement workflow manager pooling.

### 8. Output Cleanup Not Automatic
**Component**: `output.py` - `OutputManager`
**Severity**: Medium
**Status**: Manual only

**Problem**: Old outputs accumulate. `cleanup_old_outputs()` must be called manually.

**Enhancement**: Add background cleanup task or integrate with job completion.

### 9. No Model Verification
**Component**: `workflow.py` - `WorkflowManager`
**Severity**: Medium
**Status**: Unresolved

**Problem**: Engine doesn't verify required models exist in ComfyUI before generation. Fails at runtime with cryptic ComfyUI errors.

**Enhancement**: Add `get_object_info()` check for required models during workflow validation.

### 10. Limited Sampler/Scheduler Support
**Component**: `config.py` - `GenerationConfig.validate()`
**Severity**: Medium
**Status**: Warning only

**Problem**: Only warns about unsupported samplers/schedulers. Should validate against ComfyUI's actual available options.

---

## Low Priority Issues

### 11. No Batch Video Generation
**Component**: `engine.py`
**Severity**: Low
**Status**: Not implemented

**Problem**: `generate_video()` only supports single prompt. No batch/multiple prompt support.

### 12. No Prompt Templates/Enhancement
**Component**: `config.py`
**Severity**: Low
**Status**: Not implemented

**Problem**: No built-in prompt enhancement, templates, or style presets.

### 13. Fixed Output Naming
**Component**: `output.py` - `OutputManager`
**Severity**: Low
**Status**: Basic

**Problem**: Output naming uses `job_id_timestamp.ext`. No custom naming patterns.

### 14. No Webhook/Callback Support
**Component**: `api.py`
**Severity**: Low
**Status**: Planned

**Problem**: API doesn't support webhook notifications on job completion.

### 15. No Authentication/Authorization
**Component**: `api.py`
**Severity**: Low
**Status**: Not implemented

**Problem**: API has no auth. Not suitable for production without reverse proxy.

### 16. Windows Path Handling
**Component**: Various
**Severity**: Low
**Status**: Works but untested

**Problem**: Pathlib usage should handle Windows, but ComfyUI workflows may have hardcoded paths.

---

## Architecture Limitations

### 17. Tight Coupling to ComfyUI
**Severity**: Architectural
**Status**: By design

**Problem**: Engine is tightly coupled to ComfyUI REST API. Switching to different backend (e.g., direct diffusers, Triton, TensorRT) requires significant rewrite.

**Mitigation**: `ComfyUIClient` interface could be abstracted for alternative implementations.

### 18. No Queue Management
**Severity**: Architectural
**Status**: Relies on ComfyUI

**Problem**: Job queuing/priority handled by ComfyUI. No local queue management, priority, or scheduling.

### 19. No Distributed Generation
**Severity**: Architectural
**Status**: Not supported

**Problem**: Single engine instance, single ComfyUI connection. No load balancing across multiple ComfyUI instances.

---

## Documentation Gaps

### 20. Missing Workflow Creation Guide
**Severity**: Documentation
**Status**: Partial (workflows.md covers basics)

**Need**: Step-by-step guide for creating custom workflows in ComfyUI for Wan 2.2.

### 21. No Performance Benchmarks
**Severity**: Documentation
**Status**: No data

**Need**: Benchmarks for various hardware configurations (CPU, RTX 3060, RTX 4090, A100).

### 22. No Migration Guide
**Severity**: Documentation
**Status**: Not needed yet

**Future**: When API changes, need migration guide for backend integration.

---

## Tracking

| Issue | Priority | Component | Target Fix |
|-------|----------|-----------|------------|
| Workflow file mismatch | Critical | workflows/ | v1.1 |
| Local GPU testing | High | infrastructure | v1.1 |
| Image-to-video incomplete | High | workflows/ | v1.1 |
| FastAPI install | High | setup | v1.0.1 |
| Progress callbacks | Medium | engine.py | v1.2 |
| Model verification | Medium | workflow.py | v1.2 |
| Batch generation | Low | engine.py | v1.3 |
| Webhooks | Low | api.py | v1.3 |
| Auth | Low | api.py | v1.3 |

---

## Workarounds Summary

| Problem | Workaround |
|---------|------------|
| Wrong workflow type | Create correct workflow in ComfyUI, add to `workflows/` |
| No GPU | Use ComfyUI CPU mode (`--cpu` flag), expect slow generation |
| Frame count errors | Use valid durations: 0.17, 0.33, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0s at 24fps |
| No API | Use Python `GenerationEngine` directly |
| No progress | Poll `/jobs/{id}` endpoint, check `started_at` timestamp |
| Output cleanup | Run `engine.output_manager.cleanup_old_outputs(30)` periodically |
| Model errors | Verify models in ComfyUI `models/` before generation |

---

## Future Improvements (v2.0+)

1. **Multi-backend support** - Abstract ComfyUI client
2. **Distributed queue** - Redis-based job queue
3. **Prompt engineering** - Built-in templates, negative prompt presets
4. **Video editing** - Extend, interpolate, upscale existing videos
5. **Streaming output** - Progressive frame delivery
6. **Model management** - Auto-download, versioning, switching
7. **Cost tracking** - GPU time, API credits estimation
8. **A/B testing** - Compare workflow variants
9. **Fine-tuning integration** - LoRA, ControlNet support
10. **Observability** - Metrics, tracing, alerting