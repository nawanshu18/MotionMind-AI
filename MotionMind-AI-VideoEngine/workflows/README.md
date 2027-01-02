# Workflows

This directory contains ComfyUI workflow JSON files in **API format**.

---

## What is an API Format Workflow?

ComfyUI has two workflow formats:

1. **UI format** — The default format saved from the ComfyUI web interface. Contains layout information and is used to load workflows in the browser.
2. **API format** — A stripped-down format that contains only the node graph and inputs. This is what the ComfyUI `/prompt` endpoint accepts.

This engine uses API format only. To export a workflow in API format from ComfyUI:
1. Open your workflow in the ComfyUI web UI
2. Click the gear icon (Settings)
3. Enable "Dev Mode Options"
4. Click "Save (API Format)" instead of the regular Save button

---

## Naming Convention

Workflow files use descriptive model, mode, and resolution names.

| File | Model/mode | FPS | Key conditioning node |
|---|---|---:|---|
| `wan21_t2v_1b3_832x480.json` | Wan 2.1 T2V-1.3B T2V | 16 | `EmptyHunyuanLatentVideo` |
| `wan21_i2v_480p_832x480.json` | Wan 2.1 I2V-14B I2V | 16 | `WanImageToVideo` |
| `wan22_ti2v_5b_t2v_1280x704.json` | Wan 2.2 TI2V-5B T2V | 24 | `Wan22ImageToVideoLatent` |
| `wan22_ti2v_5b_i2v_1280x704.json` | Wan 2.2 TI2V-5B I2V | 24 | `Wan22ImageToVideoLatent` + `LoadImage` |

---

## What Goes Here

- Workflow JSON files committed to Git
- README and documentation

## What Does NOT Go Here

- Model weights (.safetensors, .ckpt, .pt, .pth)
- Temporary or auto-generated workflow files
- ComfyUI installation files

---

## Workflow Files

The API-format workflow files are included. Their node structure, required
inputs, and injectable fields are checked by automated tests. The Wan 2.2
graphs use `wan2.2_ti2v_5B_fp16.safetensors`, `wan2.2_vae.safetensors`, and
`umt5_xxl_fp8_e4m3fn_scaled.safetensors`; the Wan 2.1 files use their
separately declared components.

**Structural validation is not live ComfyUI testing.** These graphs have not
been submitted to a running ComfyUI instance. Real model inference and MP4
output remain unverified. `VHS_VideoCombine` also requires the
ComfyUI-VideoHelperSuite custom node at runtime.

---

## Node Requirements

Wan 2.1 remains the configured active model. The Wan 2.2 workflow defaults
are separate and do not change active-model selection; see
`video_engine/model_config.py`.
