"""Piper narration and FFmpeg audio mixing."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .utils import MediaToolError, run, tool_path


def generate_piper(text: str, output: str | Path, executable: str | None = None, model: str | None = None) -> Path:
    exe = executable or os.environ.get("PIPER_EXECUTABLE") or shutil.which("piper")
    voice = model or os.environ.get("PIPER_MODEL")
    if not exe or not Path(exe).is_file() and not shutil.which(exe):
        raise MediaToolError("Piper is missing. Set PIPER_EXECUTABLE or provide pre-generated scene audio.")
    if not voice or not Path(voice).is_file():
        raise MediaToolError("Piper voice model is missing. Set PIPER_MODEL to a .onnx model.")
    target = Path(output); target.parent.mkdir(parents=True, exist_ok=True)
    run([str(exe), "--model", str(voice), "--output_file", str(target)], input_text=text)
    return target


def audio_filter(scene_audios: list[str | Path | None], durations: list[float], music_index: int | None,
                 narration_volume: float = 1.0, music_volume: float = 0.14) -> tuple[str, str]:
    labels = []
    for i, audio in enumerate(scene_audios):
        if audio:
            label = f"n{i}"; labels.append(f"[{i}:a]atrim=duration={durations[i]},asetpts=PTS-STARTPTS,volume={narration_volume}[{label}]")
        else:
            label = f"n{i}"; labels.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={durations[i]}[{label}]")
    if not labels:
        raise ValueError("Audio timeline is empty")
    ins = "".join(f"[n{i}]" for i in range(len(scene_audios)))
    labels.append(f"{ins}concat=n={len(scene_audios)}:v=0:a=1[voice]")
    if music_index is not None:
        labels.append(f"[{music_index}:a]volume={music_volume},aloop=loop=-1:size=2147483647[music]")
        labels.append("[voice][music]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]")
    else:
        labels.append("[voice]alimiter=limit=0.95[aout]")
    return ";".join(x for x in labels if x), "[aout]"
