# MotionMind Video Processing Service

`video_engine.compose_video()` composes ordered local scene clips into an H.264/AAC MP4. It supports per-scene cuts, fades and crossfades, narration from audio or Piper text, timed scene subtitles or an existing SRT, and optional looping background music. Sources are read only. Output names are unique if the requested name already exists; all generated intermediates are temporary files inside the output directory and are cleaned up.

## Exact public signature

```python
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
    *, piper_executable: str | None = None,
    piper_model: str | None = None,
) -> CompositionResult
```

Required inputs are ordered `scene_video_paths` and matching positive `scene_durations`. Optional per-scene lists must have the same number of entries. Transition values are `cut`, `fade` or `crossfade`; omitted transitions default to cuts. Supported clip extensions: MP4, MOV, MKV, WebM, AVI, M4V. Audio extensions: WAV, MP3, M4A, AAC, FLAC, OGG. Text voiceover requires Piper executable and ONNX voice model; supplied audio paths do not. Subtitles can be supplied as an SRT file or generated from `subtitle_texts` (one cue per scene). FFmpeg's subtitle filter (libass) is required when burning subtitles.

## Input JSON example

```json
{
  "scene_video_paths": ["assets/clips/scene1.mp4", "assets/clips/scene2.mp4"],
  "scene_durations": [5, 5],
  "scene_transitions": ["fade", "crossfade"],
  "voiceover_texts": [null, null],
  "voiceover_audio_paths": ["assets/audio/one.wav", "assets/audio/two.wav"],
  "subtitle_texts": ["Welcome to MotionMind.", "Ideas become video."],
  "subtitle_srt_path": null,
  "background_music_path": "assets/music/background.mp3",
  "music_volume": 0.12,
  "narration_volume": 1.0,
  "output_dir": "output",
  "output_filename": "motionmind_demo.mp4",
  "resolution": "1280x720",
  "fps": 30
}
```

## Python usage

```python
from video_engine import compose_video

result = compose_video(
    ["assets/clips/scene1.mp4", "assets/clips/scene2.mp4"],
    [5, 5],
    scene_transitions=["fade", "crossfade"],
    voiceover_audio_paths=["assets/audio/one.wav", "assets/audio/two.wav"],
    subtitle_texts=["Welcome.", "Thanks for watching."],
    background_music_path="assets/music/background.mp3",
    output_dir="output", output_filename="final.mp4",
)
print(result.to_dict())
```

## Structured result JSON

```json
{
  "status": "success",
  "output_path": "output/final.mp4",
  "duration_seconds": 9.5,
  "resolution": "1280x720",
  "fps": 30.0,
  "file_size_bytes": 1234567,
  "error_message": null
}
```

Invalid inputs and processing failures raise `VideoCompositionError` with a specific message; no failed operation is reported as a successful result. `CompositionResult` is a dataclass with `to_dict()` for JSON serialization. Output duration may be shorter than the sum of scene durations when crossfades overlap.

## Dependencies and installation

Python 3.11+; runtime uses the standard library. Install test tooling with `python -m pip install -r requirements.txt`. Install FFmpeg and FFprobe using the OS package manager or an FFmpeg distribution, and ensure both executables are on PATH. Confirm with `ffmpeg -version` and `ffprobe -version`. Piper is optional unless narration text is used; configure `piper_executable` and `piper_model` or `PIPER_EXECUTABLE` and `PIPER_MODEL`.

## FastAPI backend integration

This module does not create an app or own HTTP routes. The existing backend can validate a request model and delegate the synchronous work to a thread:

```python
import asyncio
from video_engine import compose_video

@router.post("/videos/compose")
async def compose(request: ComposeRequest):
    result = await asyncio.to_thread(
        compose_video,
        request.scene_video_paths,
        request.scene_durations,
        scene_transitions=request.scene_transitions,
        voiceover_audio_paths=request.voiceover_audio_paths,
        subtitle_texts=request.subtitle_texts,
        background_music_path=request.background_music_path,
        output_dir="output",
    )
    return result.to_dict()
```

## Integration test

`python -m pytest -q tests/test_service_integration.py` generates two synthetic clips, voice/music WAVs, composes transitions and burned subtitles, then checks FFprobe streams, MP4 container, dimensions, FPS, duration and file size. It skips with a clear reason if FFmpeg/FFprobe are unavailable.
