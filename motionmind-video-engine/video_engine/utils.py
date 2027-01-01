"""Shared process, path and media helpers."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any


class MediaToolError(RuntimeError):
    pass


def tool_path(name: str, configured: str | None = None) -> str:
    candidate = configured or os.environ.get(name.upper()) or shutil.which(name)
    if candidate and Path(candidate).is_file():
        return str(candidate)
    raise MediaToolError(f"{name} is required. Install FFmpeg and ensure {name} is on PATH.")


def run(args: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, input=input_text, text=True, capture_output=True, check=False)
    if result.returncode:
        raise MediaToolError(f"Command failed ({result.returncode}): {' '.join(args)}\n{result.stderr[-3000:]}")
    return result


def probe(path: str | Path, ffprobe: str | None = None) -> dict[str, Any]:
    executable = tool_path("ffprobe", ffprobe)
    result = run([executable, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    return json.loads(result.stdout)


def seconds(value: float) -> str:
    return f"{max(0.0, value):.3f}"


def escape_filter_path(path: str | Path) -> str:
    return str(Path(path).resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
