# MotionMind Video Processing

Python 3.11+ scene compositor for local video clips, Piper narration or supplied audio, optional music, SRT captions and H.264/AAC MP4 output. It uses FFmpeg/FFprobe directly and has no Python media runtime dependencies.

## Setup

Install FFmpeg with `winget install --id Gyan.FFmpeg.Shared --exact` (or another FFmpeg distribution) and ensure both `ffmpeg` and `ffprobe` are on PATH. In a virtual environment run `python -m pip install -r requirements.txt`. For generated narration, install Piper and set `PIPER_EXECUTABLE` and `PIPER_MODEL` to its executable and `.onnx` voice model. Each scene can instead provide an `audio_path` WAV/audio file.

## Run

From this directory: `python examples/demo.py`. The script creates two original title card clips and writes `output/motionmind_demo.mp4` plus its SRT file. Piper must be configured for narration; without Piper, add scene audio paths or composition reports a clear error. Music is optional.

## JSON interface

```json
{
  "job_id": "motionmind-demo-001",
  "aspect_ratio": "16:9",
  "resolution": "1280x720",
  "scenes": [
    {"scene_id":"scene_01","video_path":"assets/clips/scene1.mp4","voiceover":"Welcome.","duration_sec":5,"transition":"fade"},
    {"scene_id":"scene_02","video_path":"assets/clips/scene2.mp4","voiceover":"Technology transforms the world.","duration_sec":5,"transition":"crossfade"}
  ],
  "background_music": "assets/music/background.mp3",
  "output_path": "output/motionmind_demo.mp4"
}
```

Allowed aspect ratios are `16:9`, `9:16`, and `1:1`; transitions are `cut`, `fade`, and `crossfade`. `audio_path` on a scene bypasses Piper. Relative paths resolve from the process working directory. The adapter expects local `video_path` values; planner-only visual/motion prompts must first be rendered into clips by the upstream video generator.

For FastAPI, import `compose` and call it from a worker thread (`await asyncio.to_thread(compose, plan)`) so FFmpeg work does not block the event loop. It returns job ID, MP4 and SRT paths, and a structured FFprobe validation object. Output is H.264/AAC MP4; validation checks existence, duration, resolution, aspect ratio, codecs, audio stream and container integrity.

Run tests with `python -m pytest -q`.
