"""Compose scene clips, narration, music and burned-in subtitles."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from .audio_generator import audio_filter, generate_piper
from .subtitle_generator import generate_srt
from .transitions import build_video_graph
from .utils import MediaToolError, escape_filter_path, run, tool_path
from .validator import validate_video

RATIOS = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1080, 1080)}


def compose(plan: dict[str, Any], *, ffmpeg: str | None = None, ffprobe: str | None = None,
            piper: str | None = None, piper_model: str | None = None, fps: int = 30,
            narration_volume: float = 1.0, music_volume: float = 0.14) -> dict[str, Any]:
    exe = tool_path("ffmpeg", ffmpeg)
    scenes = plan.get("scenes") or []
    if not scenes: raise ValueError("plan.scenes must contain at least one scene")
    ratio = plan.get("aspect_ratio", "16:9")
    resolution = plan.get("resolution") or "x".join(map(str, RATIOS.get(ratio, RATIOS["16:9"])))
    try: width, height = map(int, resolution.lower().split("x"))
    except Exception as exc: raise ValueError("resolution must use WIDTHxHEIGHT") from exc
    root = Path.cwd(); output = Path(plan.get("output_path", "output/final.mp4")); output.parent.mkdir(parents=True, exist_ok=True)
    inputs: list[str] = []; durations=[]; audios=[]
    for ix, scene in enumerate(scenes):
        clip = Path(scene["video_path"])
        if not clip.is_file(): raise FileNotFoundError(f"Scene {scene.get('scene_id', ix)} clip missing: {clip}")
        duration = float(scene.get("duration_sec", 0))
        if duration <= 0: raise ValueError("Each scene needs duration_sec > 0")
        durations.append(duration); inputs += ["-i", str(clip)]
        audio = scene.get("audio_path")
        narration = scene.get("voiceover", "")
        if not audio and narration:
            audio = output.parent / f".{output.stem}_{ix}_voice.wav"
            generate_piper(narration, audio, piper, piper_model)
        audios.append(audio)
    music = plan.get("background_music")
    music_index = None
    if music:
        if not Path(music).is_file(): raise FileNotFoundError(f"Background music missing: {music}")
        music_index = len(scenes); inputs += ["-stream_loop", "-1", "-i", str(music)]
    # Normalize each clip to the target canvas before applying transitions.
    graph, vout = build_video_graph(len(scenes), durations, [s.get("transition", "cut") for s in scenes], fps)
    graph = graph.replace("setpts=PTS-STARTPTS", f"setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2")
    audio_start = len(scenes) + (1 if music_index is not None else 0)
    audio_input_index = audio_start
    remapped = []
    for audio in audios:
        if audio:
            if not Path(audio).is_file(): raise FileNotFoundError(f"Scene audio missing: {audio}")
            inputs += ["-i", str(audio)]
            remapped_index = audio_input_index
            audio_input_index += 1
        else:
            inputs += ["-f", "lavfi", "-t", "1", "-i", "anullsrc=r=48000:cl=stereo"]
            remapped_index = audio_input_index
            audio_input_index += 1
        remapped.append(remapped_index)
    afilter, aout = audio_filter(remapped, durations, music_index, narration_volume, music_volume)
    graph += ";" + afilter
    srt = generate_srt(scenes, output.with_suffix(".srt"))
    vf = f"subtitles='{escape_filter_path(srt)}':force_style='FontName=Arial,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=36'"
    graph += f";{vout}[pre];[pre]{vf}[vout]"
    run([exe, "-y", *inputs, "-filter_complex", graph, "-map", "[vout]", "-map", aout,
         "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
         "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output)])
    validation = validate_video(output, expected_resolution=f"{width}x{height}", ffprobe=ffprobe)
    if not validation["valid"]: raise MediaToolError(f"Output validation failed: {json.dumps(validation)}")
    return {"job_id": plan.get("job_id"), "output_path": str(output), "subtitle_path": str(srt), "validation": validation}
