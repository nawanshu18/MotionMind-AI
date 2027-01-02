"""
MotionMind AI — Video Engine
============================

Public API surface for the AI Video and Image Generation module.

This module is responsible exclusively for generating individual video clips
from prepared prompts and structured scene data. It does NOT handle:
  - Prompt enhancement or scene segmentation (Mukta)
  - Video merging, audio or final composition (Jayesh)
  - Main application backend or APIs (Nawanshu)
  - Frontend or UI (Tanuja)

Usage
-----
    from video_engine import VideoEngine
    from video_engine.models import GenerationRequest, GenerationResult, ProjectScenes

    engine = VideoEngine()

    # Text-to-video
    result = engine.generate_video(
        prompt="Aerial mountain landscape at sunrise",
        duration=5, width=832, height=480,
    )

    # Image-to-video
    result = engine.generate_video_from_image(
        image_path="inputs/scene_frame.png",
        motion_prompt="Camera slowly pans right",
    )

    # Multi-scene batch
    result = engine.generate_multiple_scenes({
        "project_id": "demo_001",
        "scenes": [
            {"scene_id": 1, "prompt": "Mountain sunrise", "duration": 5},
            {"scene_id": 2, "prompt": "Forest waterfall", "duration": 5},
        ]
    })

Phase 12: All phases complete. Full functionality implemented.
Real generation requires ComfyUI running with the correct model loaded.
See docs/limitations.md for hardware requirements and known constraints.
"""

from video_engine.engine import VideoEngine
from video_engine.models import (
    GenerationRequest,
    GenerationMode,
    ImageToVideoRequest,
    GenerationResult,
    GenerationStatus,
    MultiSceneResult,
    ProjectScenes,
    SceneInput,
    VideoMetadata,
)

__version__ = "1.0.0"
__phase__ = 12
__author__ = "Vaibhav"
__module__ = "AI Video and Image Generation Engine"
__project__ = "MotionMind AI"

__all__ = [
    "VideoEngine",
    "GenerationRequest",
    "GenerationMode",
    "ImageToVideoRequest",
    "GenerationResult",
    "GenerationStatus",
    "MultiSceneResult",
    "ProjectScenes",
    "SceneInput",
    "VideoMetadata",
]
