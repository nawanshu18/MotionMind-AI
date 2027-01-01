"""
MotionMind AI - Video Generation Engine
A modular AI video and image generation module using Wan 2.2 and ComfyUI.
"""

from .config import GenerationConfig, VideoConfig, ImageConfig
from .workflow import WorkflowManager, WorkflowType
from .client import ComfyUIClient
from .job import JobManager, JobStatus, JobResult
from .output import OutputManager
from .engine import GenerationEngine, create_engine
from .exceptions import (
    MotionMindError,
    ConfigurationError,
    WorkflowError,
    ConnectionError,
    GenerationError,
    TimeoutError,
    OutputError,
)

__version__ = "1.0.0"
__all__ = [
    "GenerationConfig",
    "VideoConfig",
    "ImageConfig",
    "WorkflowManager",
    "WorkflowType",
    "ComfyUIClient",
    "JobManager",
    "JobStatus",
    "JobResult",
    "OutputManager",
    "GenerationEngine",
    "create_engine",
    "MotionMindError",
    "ConfigurationError",
    "WorkflowError",
    "ConnectionError",
    "GenerationError",
    "TimeoutError",
    "OutputError",
]