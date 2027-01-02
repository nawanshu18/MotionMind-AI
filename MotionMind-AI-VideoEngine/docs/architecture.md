# Architecture — MotionMind AI Video Engine

## Module Boundary

This module covers exactly one responsibility in the MotionMind AI system: converting prepared text prompts and scene data into individual video clip files using locally running open-source AI models.

```
Mukta's module                This module                Jayesh's module
(Prompt processing) ────────► (Video generation) ──────► (Video composition)
                                      │
                              Nawanshu's backend
                              (wraps and orchestrates)
```

The engine receives structured input, runs generation via ComfyUI, and returns file paths and metadata. It does not merge clips, add audio, serve HTTP APIs, or render any UI.

---

## Component Diagram

```
VideoEngine (video_engine/engine.py)
│
├── TextToVideoGenerator     (video_engine/text_to_video.py)
│   ├── WorkflowManager      (video_engine/workflow_manager.py)
│   ├── GenerationManager    (video_engine/generation_manager.py)
│   └── OutputManager        (video_engine/output_manager.py)
│
├── ImageToVideoGenerator    (video_engine/image_to_video.py)
│   └── [same dependencies as above]
│
└── MultiSceneGenerator      (video_engine/multi_scene.py)
    ├── TextToVideoGenerator
    └── ImageToVideoGenerator

ComfyUI Integration Layer (comfyui/)
│
├── ComfyUIClient            (comfyui/client.py)
│   ├── POST /prompt
│   ├── GET  /queue
│   ├── GET  /history/{id}
│   ├── GET  /view
│   ├── POST /upload/image
│   └── GET  /system_stats
│
├── ComfyUIConnection        (comfyui/connection.py)
├── QueueManager             (comfyui/queue_manager.py)
└── HistoryManager           (comfyui/history.py)
```

---

## Data Flow — Text-to-Video

```
Input (from Mukta)
  GenerationRequest {prompt, duration, width, height, fps, seed}
       │
       ▼
  VideoEngine.generate_video()
       │
       ▼
  WorkflowManager.build_text_to_video_payload()
  → loads workflow JSON from workflows/
  → injects prompt, dimensions, seed
  → returns ComfyUI API payload dict
       │
       ▼
  GenerationManager.submit_and_wait()
  → ComfyUIClient.submit_prompt()   → POST /prompt
  → QueueManager.wait_for_completion()
      → polls GET /queue every N seconds
      → polls GET /history/{id} for completion
  → returns history entry
       │
       ▼
  HistoryManager.get_output_videos()
  → parses history to find generated filename
       │
       ▼
  OutputManager.retrieve_output()
  → ComfyUIClient.download_output()  → GET /view
  → saves to outputs/{job_id}.mp4
       │
       ▼
  OutputManager.validate_output()
  → runs FFprobe on saved file
  → returns VideoMetadata {duration, width, height, fps, codec, file_size}
       │
       ▼
Output (to Jayesh / Nawanshu)
  GenerationResult {job_id, status, output_path, metadata, error}
```

---

## Data Flow — Image-to-Video

Same as text-to-video, with one additional step before payload construction:

```
  ComfyUIClient.upload_image()       → POST /upload/image
  → returns stored_filename
  → WorkflowManager uses stored_filename in image node
```

---

## Data Flow — Multi-Scene

```
ProjectScenes {project_id, scenes: [SceneInput, ...]}
       │
       ▼
  MultiSceneGenerator.generate()
       │
       ├── for scene in scenes:
       │       if scene.image_path:
       │           ImageToVideoGenerator.generate()
       │       else:
       │           TextToVideoGenerator.generate()
       │       → append GenerationResult to results[]
       │
       ▼
MultiSceneResult {results: [GenerationResult, ...]}
  → individual output_path per scene
  → clips NOT merged (Jayesh's responsibility)
```

---

## Key Design Decisions

### ComfyUI client is isolated

All HTTP communication with ComfyUI is in `comfyui/`. The generation engine never constructs HTTP requests directly. This makes the client independently testable and swappable.

### Sequential multi-scene generation (Phase 10 default)

Each scene is generated one at a time. Reasons:
- ComfyUI is single-threaded for GPU operations
- Parallel submissions would compete for VRAM
- Failure isolation is cleaner with sequential execution
- Parallel execution considered only in Phase 11 after hardware profiling

### Pydantic for all data boundaries

Every input and output uses Pydantic models. This gives automatic validation, clear error messages, and a machine-readable schema for Nawanshu's backend integration.

### FFprobe for metadata only

FFprobe is used only to inspect generated files after download. No video editing, transcoding, or manipulation is performed.

### NotImplementedError for future phases

Methods planned for later phases raise `NotImplementedError` with a descriptive message naming the target phase. This prevents accidental partial use and documents the build order clearly.

---

## Interface Contract with Other Team Members

### What Mukta's module provides (input)

```python
# Minimum required
{"project_id": str, "scenes": [{"scene_id": int, "prompt": str, "duration": float}]}

# Optional per scene
{"negative_prompt": str, "width": int, "height": int, "fps": int, "seed": int, "image_path": str}
```

### What this module provides (output)

```python
# Per-scene GenerationResult
{
    "job_id": str,          # UUID
    "scene_id": int,        # from input
    "project_id": str,      # from input
    "status": str,          # "completed" | "failed"
    "output_path": str,     # absolute path to .mp4 file
    "metadata": {
        "duration": float,  # from FFprobe
        "width": int,
        "height": int,
        "fps": float,
        "codec": str,
        "file_size": int
    },
    "error": str | None
}
```

All output_path values in the MultiSceneResult are independent clip files for Jayesh to merge and compose.
