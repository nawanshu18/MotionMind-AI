"""Video transition filter graph helpers."""
from __future__ import annotations

from .utils import seconds


def build_video_graph(count: int, durations: list[float], transitions: list[str], fps: int = 30) -> tuple[str, str]:
    if count < 1 or len(durations) != count:
        raise ValueError("At least one scene and a duration per scene are required")
    if any(t not in {"cut", "fade", "crossfade"} for t in transitions):
        raise ValueError("Transitions must be cut, fade or crossfade")
    parts = []
    for i in range(count):
        parts.append(f"[{i}:v]trim=duration={seconds(durations[i])},setpts=PTS-STARTPTS,fps={fps},format=yuv420p[v{i}]")
    current = "v0"
    elapsed = durations[0]
    for i in range(1, count):
        mode = transitions[i]
        if mode == "crossfade":
            overlap = min(0.5, durations[i] / 3, durations[i-1] / 3)
            offset = max(0, elapsed - overlap)
            out = f"mix{i}"
            parts.append(f"[{current}][v{i}]xfade=transition=fade:duration={seconds(overlap)}:offset={seconds(offset)}[{out}]")
            elapsed += durations[i] - overlap
        elif mode == "fade":
            out = f"mix{i}"
            parts.append(f"[{current}]fade=t=out:st={seconds(max(0,elapsed-0.35))}:d=0.35[{out}a]")
            parts.append(f"[v{i}]fade=t=in:st=0:d=0.35[{out}b]")
            parts.append(f"[{out}a][{out}b]concat=n=2:v=1:a=0[{out}]")
            elapsed += durations[i]
        else:
            out = f"mix{i}"
            parts.append(f"[{current}][v{i}]concat=n=2:v=1:a=0[{out}]")
            elapsed += durations[i]
        current = out
    return ";".join(parts), f"[{current}]"
