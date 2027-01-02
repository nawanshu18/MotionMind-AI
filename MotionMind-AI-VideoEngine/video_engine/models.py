"""
video_engine/models.py
======================

Pydantic models for all structured inputs, outputs and internal data
used by the Video Engine.

These models define the exact interface contract between:
  - Mukta's prompt-processing module (provides input)
  - This generation engine (consumes input, produces output)
  - Jayesh's video-processing module (consumes output paths)
  - Nawanshu's main backend (wraps this engine)

No model in this file implements any logic — they are pure data schemas.
"""

from __future__ import annotations

import uuid
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class GenerationStatus(str, Enum):
    """Lifecycle states of a single generation job."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class GenerationMode(str, Enum):
    """Whether the job is text-to-video or image-to-video."""
    TEXT_TO_VIDEO = "text_to_video"
    IMAGE_TO_VIDEO = "image_to_video"


# ---------------------------------------------------------------------------
# Input models
# ---------------------------------------------------------------------------

class GenerationRequest(BaseModel):
    """
    Input parameters for a text-to-video generation job.

    This is the primary input accepted from Mukta's scene data.
    All fields except `prompt` have sensible defaults that can be
    overridden per-scene or per-project.
    """

    prompt: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Text description of the scene to generate. Prepared by Mukta's module.",
    )
    negative_prompt: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Elements to suppress in the generated video.",
    )
    duration: float = Field(
        default=5.0,
        ge=1.0,
        le=30.0,
        description="Target video duration in seconds.",
    )
    width: int = Field(
        default=832,
        ge=64,
        le=2048,
        description="Output video width in pixels.",
    )
    height: int = Field(
        default=480,
        ge=64,
        le=2048,
        description="Output video height in pixels.",
    )
    fps: int = Field(
        default=16,
        ge=1,
        le=60,
        description="Output frames per second.",
    )
    seed: int = Field(
        default=-1,
        ge=-1,
        description="Random seed. Use -1 for a random seed each run.",
    )
    workflow_name: Optional[str] = Field(
        default=None,
        description=(
            "Name of a specific ComfyUI workflow JSON file to use. "
            "If None, the engine selects the default workflow for the active model."
        ),
    )

    @field_validator("width", "height")
    @classmethod
    def must_be_divisible_by_8(cls, v: int) -> int:
        """Most video models require dimensions divisible by 8."""
        if v % 8 != 0:
            raise ValueError(f"Dimension {v} must be divisible by 8.")
        return v

    model_config = {"frozen": False}


class ImageToVideoRequest(BaseModel):
    """
    Input parameters for an image-to-video generation job.

    The motion_prompt is prepared text, already supplied by Mukta's module.
    This engine does not enhance or modify it.
    """

    image_path: str = Field(
        ...,
        description="Absolute or relative path to the input image file.",
    )
    motion_prompt: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Text describing desired motion or camera movement. Prepared by Mukta's module.",
    )
    negative_prompt: Optional[str] = Field(
        default=None,
        max_length=2000,
    )
    duration: float = Field(
        default=5.0,
        ge=1.0,
        le=30.0,
    )
    seed: int = Field(default=-1, ge=-1)
    workflow_name: Optional[str] = Field(default=None)

    @field_validator("image_path")
    @classmethod
    def image_must_exist(cls, v: str) -> str:
        """Validate that the input image exists at the given path."""
        p = Path(v)
        if not p.exists():
            raise ValueError(f"Input image not found: {v}")
        if not p.is_file():
            raise ValueError(f"Input image path is not a file: {v}")
        suffix = p.suffix.lower()
        allowed = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
        if suffix not in allowed:
            raise ValueError(
                f"Unsupported image format '{suffix}'. Allowed: {allowed}"
            )
        return str(p.resolve())

    model_config = {"frozen": False}


class SceneInput(BaseModel):
    """
    A single scene entry from Mukta's structured scene JSON.

    Matches the exact format agreed with the prompt-processing module.
    """

    scene_id: int = Field(..., ge=1, description="Sequential scene identifier.")
    prompt: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Scene description prepared by Mukta's module.",
    )
    duration: float = Field(default=5.0, ge=1.0, le=30.0)
    negative_prompt: Optional[str] = Field(default=None, max_length=2000)
    width: Optional[int] = Field(default=None, ge=64, le=2048)
    height: Optional[int] = Field(default=None, ge=64, le=2048)
    fps: Optional[int] = Field(default=None, ge=1, le=60)
    seed: int = Field(default=-1, ge=-1)
    image_path: Optional[str] = Field(
        default=None,
        description="If set, this scene uses image-to-video. Path to the input image.",
    )


class ProjectScenes(BaseModel):
    """
    Top-level structured input accepted by generate_multiple_scenes().

    This is the complete scene package produced by Mukta's module and
    passed to this engine for generation.
    """

    project_id: str = Field(
        ...,
        min_length=1,
        description="Unique project identifier assigned by Mukta's or Nawanshu's module.",
    )
    scenes: list[SceneInput] = Field(
        ...,
        min_length=1,
        description="Ordered list of scenes to generate. Each becomes an independent clip.",
    )
    default_width: int = Field(default=832, ge=64, le=2048)
    default_height: int = Field(default=480, ge=64, le=2048)
    default_fps: int = Field(default=16, ge=1, le=60)

    @field_validator("scenes")
    @classmethod
    def scene_ids_must_be_unique(cls, scenes: list[SceneInput]) -> list[SceneInput]:
        ids = [s.scene_id for s in scenes]
        if len(ids) != len(set(ids)):
            raise ValueError("Scene IDs must be unique within a project.")
        return scenes

    @model_validator(mode="after")
    def apply_project_defaults_to_scenes(self) -> "ProjectScenes":
        """
        Apply project-level defaults to any scene that did not specify
        its own width, height, or fps.
        """
        for scene in self.scenes:
            if scene.width is None:
                scene.width = self.default_width
            if scene.height is None:
                scene.height = self.default_height
            if scene.fps is None:
                scene.fps = self.default_fps
        return self


# ---------------------------------------------------------------------------
# Output models
# ---------------------------------------------------------------------------

class VideoMetadata(BaseModel):
    """
    Verified metadata extracted from a generated video file by FFprobe.

    All values here reflect what was ACTUALLY measured from the output file,
    not what was requested. Discrepancies are expected and should be surfaced.
    """

    duration: Optional[float] = Field(default=None, description="Actual duration in seconds.")
    width: Optional[int] = Field(default=None, description="Actual width in pixels.")
    height: Optional[int] = Field(default=None, description="Actual height in pixels.")
    fps: Optional[float] = Field(default=None, description="Actual frame rate.")
    codec: Optional[str] = Field(default=None, description="Video codec name (e.g. 'h264').")
    file_size: Optional[int] = Field(default=None, description="File size in bytes.")
    frame_count: Optional[int] = Field(default=None, description="Total number of frames.")


class GenerationResult(BaseModel):
    """
    The structured result returned for every generation job.

    This is the primary output contract between this module and:
      - Jayesh's video processing module (which reads output_path)
      - Nawanshu's main backend (which reads status and metadata)
    """

    job_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique identifier for this generation job.",
    )
    scene_id: Optional[int] = Field(
        default=None,
        description="Scene identifier, present when generated as part of a multi-scene project.",
    )
    project_id: Optional[str] = Field(
        default=None,
        description="Project identifier, present for multi-scene jobs.",
    )
    status: GenerationStatus = Field(default=GenerationStatus.PENDING)
    mode: GenerationMode = Field(default=GenerationMode.TEXT_TO_VIDEO)
    output_path: Optional[str] = Field(
        default=None,
        description="Path to the generated video file. Populated on successful completion.",
    )
    metadata: Optional[VideoMetadata] = Field(
        default=None,
        description="Verified metadata extracted from the generated file. None if generation failed.",
    )
    error: Optional[str] = Field(
        default=None,
        description="Error description if status is FAILED. None on success.",
    )
    comfyui_prompt_id: Optional[str] = Field(
        default=None,
        description="The prompt ID assigned by ComfyUI for this job.",
    )
    generation_time_seconds: Optional[float] = Field(
        default=None,
        description="Wall-clock time taken for generation in seconds.",
    )

    def is_successful(self) -> bool:
        return self.status == GenerationStatus.COMPLETED and self.output_path is not None

    def to_dict(self) -> dict:
        """Return a plain dict suitable for JSON serialisation."""
        return self.model_dump()


class MultiSceneResult(BaseModel):
    """
    Aggregated result for a multi-scene generation job.

    Contains individual GenerationResult objects for each scene.
    Clips are NOT merged here — merging is Jayesh's responsibility.
    """

    project_id: str
    total_scenes: int
    completed_scenes: int = 0
    failed_scenes: int = 0
    results: list[GenerationResult] = Field(default_factory=list)

    @property
    def all_completed(self) -> bool:
        return self.completed_scenes == self.total_scenes

    @property
    def has_failures(self) -> bool:
        return self.failed_scenes > 0

    def summary(self) -> dict:
        return {
            "project_id": self.project_id,
            "total_scenes": self.total_scenes,
            "completed_scenes": self.completed_scenes,
            "failed_scenes": self.failed_scenes,
            "all_completed": self.all_completed,
            "output_paths": [
                r.output_path for r in self.results if r.output_path is not None
            ],
        }
