"""Stable public API for composing a sequence of clips into an MP4."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

from .audio_generator import generate_piper
from .subtitle_generator import generate_srt
from .utils import MediaToolError, run, tool_path
from .validator import validate_video


class VideoCompositionError(ValueError):
    """Invalid composition input or an unsuccessful media operation."""


@dataclass(frozen=True)
class CompositionResult:
    status: str
    output_path: str
    duration_seconds: float | None
    resolution: str
    fps: float | None
    file_size_bytes: int
    error_message: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def compose_video(
    scene_video_paths: Sequence[str | Path],
    scene_durations: Sequence[float],
    scene_transitions: Sequence[str] | None = None,
    voiceover_texts: Sequence[str | None] | None = None,
    voiceover_audio_paths: Sequence[str | Path | None] | None = None,
    subtitle_texts: Sequence[str | None] | None = None,
    subtitle_srt_path: str | Path | None = None,
    background_music_path: str | Path | None = None,
    music_volume: float = 0.14,
    narration_volume: float = 1.0,
    output_dir: str | Path = "output",
    output_filename: str = "composed_video.mp4",
    resolution: str = "1280x720",
    fps: int = 30,
    *,
    piper_executable: str | None = None,
    piper_model: str | None = None,
) -> CompositionResult:
    """Compose timed scenes, audio and subtitles. New output names avoid overwriting files.

    Subtitle text uses each scene duration. Existing scene audio paths take priority over
    generated Piper speech. Errors are raised as VideoCompositionError with actionable text.
    """
    try:
        clips = [Path(p) for p in scene_video_paths]
        durations = [float(d) for d in scene_durations]
        n = len(clips)
        if n == 0 or len(durations) != n:
            raise VideoCompositionError("Provide at least one clip and exactly one duration per clip")
        if any(d <= 0 for d in durations):
            raise VideoCompositionError("Scene durations must be greater than zero")
        transitions = list(scene_transitions or ["cut"] * n)
        if len(transitions) != n or any(t not in {"cut", "fade", "crossfade"} for t in transitions):
            raise VideoCompositionError("scene_transitions must have one cut/fade/crossfade value per scene")
        if not output_filename.lower().endswith(".mp4") or Path(output_filename).name != output_filename:
            raise VideoCompositionError("output_filename must be a plain filename ending in .mp4")
        if fps <= 0:
            raise VideoCompositionError("fps must be a positive integer")
        try: width, height = map(int, resolution.lower().split("x"))
        except Exception as exc: raise VideoCompositionError("resolution must have WIDTHxHEIGHT form") from exc
        if width <= 0 or height <= 0: raise VideoCompositionError("resolution dimensions must be positive")
        for path in clips:
            if not path.is_file(): raise VideoCompositionError(f"Input video does not exist: {path}")
            if path.suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}:
                raise VideoCompositionError(f"Unsupported video format: {path}")
        voices = list(voiceover_audio_paths or [None] * n)
        texts = list(voiceover_texts or [None] * n)
        captions = list(subtitle_texts or [None] * n)
        if any(len(x) != n for x in (voices, texts, captions)):
            raise VideoCompositionError("voiceover_texts, voiceover_audio_paths and subtitle_texts must match scene count")
        for p in voices:
            if p and (not Path(p).is_file() or Path(p).suffix.lower() not in {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}):
                raise VideoCompositionError(f"Missing or unsupported voiceover audio: {p}")
        if subtitle_srt_path and (not Path(subtitle_srt_path).is_file() or Path(subtitle_srt_path).suffix.lower() != ".srt"):
            raise VideoCompositionError(f"Subtitle file must be an existing .srt: {subtitle_srt_path}")
        if background_music_path and (not Path(background_music_path).is_file() or Path(background_music_path).suffix.lower() not in {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}):
            raise VideoCompositionError(f"Missing or unsupported background music: {background_music_path}")
        if not 0 <= music_volume <= 2 or not 0 <= narration_volume <= 4:
            raise VideoCompositionError("music_volume must be 0..2 and narration_volume 0..4")
        ffmpeg = tool_path("ffmpeg"); ffprobe = tool_path("ffprobe")
        outdir = Path(output_dir)
        outdir.mkdir(parents=True, exist_ok=True)
        if not outdir.is_dir() or not os.access(outdir, os.W_OK):
            raise VideoCompositionError(f"Output directory is not writable: {outdir}")
        output = outdir / output_filename
        if output.exists():
            output = outdir / f"{Path(output_filename).stem}_{uuid.uuid4().hex[:8]}.mp4"
        with tempfile.TemporaryDirectory(prefix="motionmind-", dir=outdir) as tmp:
            tmpdir = Path(tmp)
            audio_paths: list[Path | None] = []
            for i in range(n):
                if voices[i]: audio_paths.append(Path(voices[i]))
                elif texts[i]:
                    generated = tmpdir / f"voice_{i}.wav"
                    generate_piper(str(texts[i]), generated, piper_executable, piper_model)
                    audio_paths.append(generated)
                else: audio_paths.append(None)
            srt = Path(subtitle_srt_path) if subtitle_srt_path else None
            if not srt and any(captions):
                srt = tmpdir / "captions.srt"
                generate_srt([{"duration_sec": durations[i], "voiceover": captions[i] or "", "transition": transitions[i]} for i in range(n)], srt)
            args = [ffmpeg, "-y"]
            for clip in clips: args += ["-i", str(clip)]
            music_index = None
            if background_music_path:
                music_index = len(args)  # corrected below after counting input arguments
                args += ["-stream_loop", "-1", "-i", str(background_music_path)]
            # Build normalized video inputs in a graph, keeping sources read-only.
            filters=[]
            for i,d in enumerate(durations):
                filters.append(f"[{i}:v]trim=duration={d},setpts=PTS-STARTPTS,fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p[v{i}]")
            current="v0"; elapsed=durations[0]
            for i in range(1,n):
                label=f"vjoin{i}"
                if transitions[i] == "crossfade":
                    cross=min(.5,durations[i]/3,durations[i-1]/3)
                    filters.append(f"[{current}][v{i}]xfade=transition=fade:duration={cross}:offset={max(0,elapsed-cross)}[{label}]")
                    elapsed += durations[i]-cross
                elif transitions[i] == "fade":
                    filters.append(f"[{current}]fade=t=out:st={max(0,elapsed-.3)}:d=.3[{label}a];[v{i}]fade=t=in:st=0:d=.3[{label}b];[{label}a][{label}b]concat=n=2:v=1:a=0[{label}]")
                    elapsed += durations[i]
                else:
                    filters.append(f"[{current}][v{i}]concat=n=2:v=1:a=0[{label}]"); elapsed += durations[i]
                current=label
            audio_base=n+(1 if background_music_path else 0); audio_indexes=[]
            for i,p in enumerate(audio_paths):
                if p:
                    args += ["-i", str(p)]; audio_indexes.append(audio_base); audio_base += 1
                else:
                    args += ["-f", "lavfi", "-t", str(durations[i]), "-i", "anullsrc=r=48000:cl=stereo"]
                    audio_indexes.append(audio_base); audio_base += 1
            for i,d in enumerate(durations): filters.append(f"[{audio_indexes[i]}:a]atrim=duration={d},asetpts=PTS-STARTPTS,volume={narration_volume}[a{i}]")
            filters.append("".join(f"[a{i}]" for i in range(n))+f"concat=n={n}:v=0:a=1[voice]")
            if music_index is not None:
                music_index=n
                filters.append(f"[{music_index}:a]volume={music_volume},atrim=duration={elapsed}[music];[voice][music]amix=inputs=2:duration=first,alimiter=limit=.95[aout]")
            else: filters.append("[voice]alimiter=limit=.95[aout]")
            if srt:
                escaped=str(srt.resolve()).replace("\\","/").replace(":",r"\:").replace("'",r"\'")
                filters.append(f"[{current}]subtitles='{escaped}':force_style='FontName=Arial,FontSize=22,Outline=2,Shadow=1,Alignment=2,MarginV=36'[vout]")
                vmap="[vout]"
            else: vmap=f"[{current}]"
            run([*args,"-filter_complex",";".join(filters),"-map",vmap,"-map","[aout]","-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p","-r",str(fps),"-c:a","aac","-b:a","160k","-movflags","+faststart",str(output)])
        result=validate_video(output,expected_resolution=resolution,ffprobe=ffprobe)
        if not result.get("valid"): raise VideoCompositionError(f"Output validation failed: {json.dumps(result)}")
        data=__import__("subprocess").run([ffprobe,"-v","error","-select_streams","v:0","-show_entries","stream=avg_frame_rate","-of","default=noprint_wrappers=1:nokey=1",str(output)],capture_output=True,text=True,check=True).stdout.strip()
        num,den=data.split("/"); actual_fps=float(num)/float(den)
        return CompositionResult("success",str(output),result["duration_sec"],resolution,actual_fps,output.stat().st_size)
    except Exception as exc:
        if isinstance(exc, VideoCompositionError): raise
        raise VideoCompositionError(str(exc)) from exc
