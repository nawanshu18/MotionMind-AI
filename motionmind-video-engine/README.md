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

Python 3.11+; runtime uses the standard library. Install test tooling with `python -m pip install -r requirements.txt`. Install FFmpeg and FFprobe using the OS package manager or an FFmpeg distribution, and ensure both executables are on PATH. On Windows, add the directory containing both `ffmpeg.exe` and `ffprobe.exe` to the user PATH, then open a new PowerShell and run `ffmpeg -version` and `ffprobe -version`. In the current Codex execution environment on 2027-01-01, both commands were **not found**, and a search of `C:\` found no executable. Therefore no installed or tested FFmpeg/FFprobe version can be claimed here. The service requires a build with `libx264` and libass subtitles enabled. Piper is optional unless narration text is used; configure `piper_executable` and `piper_model` or `PIPER_EXECUTABLE` and `PIPER_MODEL`.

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

Run from this directory with `python -m pytest -q tests`. On 2027-01-01 the observed result was **4 passed, 1 skipped**; the skipped case is the end-to-end FFmpeg composition test because FFmpeg and FFprobe were not accessible in the Codex environment. Running pytest from the repository root without adding this module directory to `PYTHONPATH` failed collection with `ModuleNotFoundError: video_engine`.

The end-to-end test is implemented to generate synthetic clips and voice/music tones, compose two ordered scenes with crossfade and subtitles, and check MP4 streams, resolution, FPS, duration and size. It has **not been executed successfully** in this environment. No demo MP4 or FFprobe JSON evidence is available yet; Piper was not tested.

## Demo verification status

### Verified run (2027-01-01)

This Codex PowerShell session used `C:\Tools\ffmpeg\bin`. `ffmpeg -version` reported `ffmpeg version 9.1-full_build-www.gyan.dev`; `ffprobe -version` reported the same 9.1 build. The build reports libx264 and libass support.

Ran `python -m pytest -q` from this module directory: **5 passed**. Generated two 3-second synthetic 640x360/24 fps clips, a 3-second synthetic voiceover WAV and a 3-second synthetic background-music WAV. Piper was not used or tested. Called the actual `compose_video()` with both clips in order, a cut then crossfade, both voiceover inputs, music at 0.08 volume, and two subtitle cues. The subtitles were burned into the output video. Then ran FFprobe and decoded the final MP4 fully with FFmpeg (`ffmpeg -v error -i demo\motionmind_demo.mp4 -f null NUL`, exit 0).

Verified output:

- MP4: `demo/motionmind_demo.mp4` (137,415 bytes)
- Duration: 6.000 seconds (FFprobe format duration; video stream duration 5.500 seconds)
- Resolution: 640x360
- Frame rate: 24/1 (24 fps)
- Video: H.264
- Audio: AAC LC
- Streams: one video and one audio stream
- FFprobe report: `demo/ffprobe_report.json`

Synthetic input evidence is saved alongside the output as `demo/scene_one.mp4`, `demo/scene_two.mp4`, `demo/voiceover.wav`, and `demo/background_music.wav`. These audio tones are test signals, not speech; Piper was not configured. The final MP4 was generated and successfully inspected, but audible speech quality and Piper narration remain unverified.
