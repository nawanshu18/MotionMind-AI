"""Structured FFprobe-based output validation."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .utils import MediaToolError, probe


def validate_video(path: str | Path, *, expected_resolution: str | None = None,
                   expected_duration: float | None = None, ffprobe: str | None = None) -> dict[str, Any]:
    target = Path(path)
    result: dict[str, Any] = {"path": str(target), "exists": target.is_file(), "valid": False, "checks": {}, "errors": []}
    if not target.is_file():
        result["errors"].append("File does not exist")
        return result
    try:
        data = probe(target, ffprobe)
        streams = data.get("streams", []); video = next((x for x in streams if x.get("codec_type") == "video"), None)
        audio = next((x for x in streams if x.get("codec_type") == "audio"), None)
        duration = float(data.get("format", {}).get("duration", 0))
        resolution = f"{video.get('width')}x{video.get('height')}" if video else None
        ratio = round(video["width"] / video["height"], 4) if video and video.get("height") else None
        result.update({"duration_sec": duration, "resolution": resolution, "aspect_ratio": ratio,
                       "video_codec": video.get("codec_name") if video else None,
                       "audio_codec": audio.get("codec_name") if audio else None,
                       "container": data.get("format", {}).get("format_name")})
        checks = {"duration_positive": duration > 0, "video_stream": video is not None,
                  "audio_stream": audio is not None, "h264": bool(video and video.get("codec_name") == "h264"),
                  "mp4_container": "mp4" in data.get("format", {}).get("format_name", "")}
        if expected_resolution: checks["resolution_matches"] = resolution == expected_resolution
        if expected_duration is not None: checks["duration_matches"] = abs(duration - expected_duration) <= 1.0
        result["checks"] = checks; result["valid"] = all(checks.values())
        if not result["valid"]: result["errors"].append("One or more media checks failed")
    except (MediaToolError, ValueError, KeyError) as exc:
        result["errors"].append(str(exc))
    return result
