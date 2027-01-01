"""Create timed SRT files from scene narration."""
from __future__ import annotations

from pathlib import Path


def timestamp(value: float) -> str:
    ms = round(max(0, value) * 1000)
    h, ms = divmod(ms, 3_600_000); m, ms = divmod(ms, 60_000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def generate_srt(scenes: list[dict], output: str | Path, *, crossfade: float = 0.5) -> Path:
    cursor, rows = 0.0, []
    for index, scene in enumerate(scenes, 1):
        duration = float(scene["duration_sec"])
        text = str(scene.get("voiceover") or "").strip()
        if text:
            rows.extend([str(len(rows)//3 + 1), f"{timestamp(cursor)} --> {timestamp(cursor + duration)}", text.replace("\n", " "), ""])
        cursor += duration
        if index < len(scenes) and scene.get("transition") == "crossfade":
            cursor -= min(crossfade, duration / 3)
    target = Path(output); target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(rows), encoding="utf-8")
    return target
