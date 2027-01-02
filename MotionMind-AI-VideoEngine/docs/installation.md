# Installation Guide

## Prerequisites

Before installing this module, confirm the following are available on your system:

- Windows 10 or 11 (64-bit)
- Python 3.12 (recommended; 3.10+ may work with adjustments)
- Git
- An NVIDIA GPU with sufficient VRAM (determined in Phase 2)
- NVIDIA drivers and CUDA toolkit (version determined after hardware check)
- ComfyUI installed separately (see below)
- FFmpeg with FFprobe on your system PATH

---

## Step 1 — Clone or Set Up the Project

The project directory is:

```
MotionMind-AI-VideoEngine/
```

If starting fresh:

```powershell
cd "C:\Users\vaibh\OneDrive\Desktop\new project video generation"
# Directory already created by Phase 1
cd MotionMind-AI-VideoEngine
```

---

## Step 2 — Create a Python Virtual Environment

```powershell
python -m venv venv
venv\Scripts\activate
```

Confirm the correct Python version:

```powershell
python --version
# Expected: Python 3.12.x
```

---

## Step 3 — Install PyTorch (CUDA version depends on your hardware)

> **Run the hardware check first (Phase 2) to determine your CUDA version.**

After Phase 2, install PyTorch with the correct CUDA version. Examples:

For CUDA 12.1:
```powershell
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

For CUDA 11.8:
```powershell
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

For CPU-only (no GPU, not recommended for video generation):
```powershell
pip install torch torchvision torchaudio
```

---

## Step 4 — Install Project Dependencies

```powershell
pip install -r requirements.txt
```

---

## Step 5 — Configure Environment Variables

```powershell
copy .env.example .env
```

Edit `.env` with your settings. The most important values:

```
COMFYUI_BASE_URL=http://127.0.0.1:8188
OUTPUT_DIR=outputs
LOG_LEVEL=INFO
```

---

## Step 6 — Install FFmpeg

FFmpeg is required for output validation (FFprobe is included with FFmpeg).

Download from: https://ffmpeg.org/download.html

After installing, verify:

```powershell
ffprobe -version
```

---

## Step 7 — Install ComfyUI (separate installation)

ComfyUI is installed separately from this module. It runs as an independent local server.

Official ComfyUI repository: https://github.com/comfyanonymous/ComfyUI

Basic installation steps (after Phase 2 hardware check):

```powershell
# In a separate directory (NOT inside MotionMind-AI-VideoEngine)
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI
pip install -r requirements.txt
```

Start ComfyUI:
```powershell
python main.py --listen 127.0.0.1 --port 8188
```

> Do not install ComfyUI inside the `MotionMind-AI-VideoEngine/` folder.
> It contains large model weight files that must not be committed to Git.

---

## Step 8 — Run Hardware Check

```powershell
python scripts/hardware_check.py
```

(Full implementation in Phase 2)

---

## Step 9 — Verify ComfyUI Connection

After starting ComfyUI:

```powershell
python scripts/comfyui_check.py
```

(Full implementation in Phase 5)

---

## Step 10 — Run Tests

```powershell
pytest tests/ -v
```

Phase 1 tests confirm the architecture is intact.
Full generation tests require Phase 7–10 to be complete.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `ModuleNotFoundError: No module named 'video_engine'` | Activate the venv: `venv\Scripts\activate` |
| `ffprobe not found` | Install FFmpeg and add it to PATH |
| `ComfyUI not reachable` | Start ComfyUI with `python main.py` |
| CUDA not detected | Check NVIDIA drivers and CUDA toolkit installation |
| Out of VRAM error | Reduce resolution or use a smaller model (Phase 3 guidance) |
