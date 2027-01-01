"""
MotionMind AI - Configuration Management
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any
import uuid
import logging
import os

from .exceptions import ConfigurationError

logger = logging.getLogger(__name__)


def get_env(key: str, default: str) -> str:
    """Get environment variable with default."""
    return os.getenv(key, default)


def get_env_int(key: str, default: int) -> int:
    """Get environment variable as integer with default."""
    try:
        return int(os.getenv(key, str(default)))
    except ValueError:
        return default


def get_env_float(key: str, default: float) -> float:
    """Get environment variable as float with default."""
    try:
        return float(os.getenv(key, str(default)))
    except ValueError:
        return default


@dataclass
class GenerationConfig:
    """Base configuration for generation tasks."""
    prompt: str
    negative_prompt: str = ""
    width: int = 1280
    height: int = 704
    seed: Optional[int] = None
    steps: int = 20
    cfg: float = 5.0
    sampler_name: str = "uni_pc"
    scheduler: str = "simple"
    denoise: float = 1.0

    def validate(self) -> bool:
        """Validate configuration parameters."""
        if not self.prompt or not self.prompt.strip():
            raise ConfigurationError("Prompt cannot be empty.")

        if self.width <= 0 or self.height <= 0:
            raise ConfigurationError(f"Invalid resolution: {self.width}x{self.height}")

        if self.steps <= 0:
            raise ConfigurationError(f"Steps must be positive, got {self.steps}")

        if self.cfg <= 0:
            raise ConfigurationError(f"CFG must be positive, got {self.cfg}")

        if not (0 < self.denoise <= 1):
            raise ConfigurationError(f"Denoise must be in (0, 1], got {self.denoise}")

        valid_samplers = ["uni_pc", "euler", "euler_ancestral", "dpmpp_2m", "dpmpp_sde", "ddim"]
        if self.sampler_name not in valid_samplers:
            logger.warning(f"Sampler '{self.sampler_name}' may not be supported. Valid: {valid_samplers}")

        valid_schedulers = ["simple", "normal", "karras", "exponential", "sgm_uniform"]
        if self.scheduler not in valid_schedulers:
            logger.warning(f"Scheduler '{self.scheduler}' may not be supported. Valid: {valid_schedulers}")

        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for workflow application."""
        return {
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "width": self.width,
            "height": self.height,
            "seed": self.seed,
            "steps": self.steps,
            "cfg": self.cfg,
            "sampler_name": self.sampler_name,
            "scheduler": self.scheduler,
            "denoise": self.denoise,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GenerationConfig":
        """Create config from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class VideoConfig(GenerationConfig):
    """Configuration for video generation."""
    duration: float = 5.0
    fps: int = 24

    def validate(self) -> bool:
        super().validate()

        if self.duration <= 0:
            raise ConfigurationError(f"Duration must be positive, got {self.duration}")

        if self.fps <= 0:
            raise ConfigurationError(f"FPS must be positive, got {self.fps}")

        # Wan 2.2 requires frame count = 4n + 1
        frame_count = int(self.duration * self.fps) + 1
        if (frame_count - 1) % 4 != 0:
            raise ConfigurationError(
                f"Frame count {frame_count} must follow 4n+1 rule for Wan 2.2. "
                f"Adjust duration or FPS. Valid frame counts: 5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53, 57, 61, 65, 69, 73, 77, 81, 85, 89, 93, 97, 101, 105, 109, 113, 117, 121, ..."
            )

        return True

    @property
    def frame_count(self) -> int:
        """Calculate frame count from duration and FPS."""
        return int(self.duration * self.fps) + 1


@dataclass
class ImageConfig(GenerationConfig):
    """Configuration for image generation."""
    batch_size: int = 1

    def validate(self) -> bool:
        super().validate()

        if self.batch_size <= 0:
            raise ConfigurationError(f"Batch size must be positive, got {self.batch_size}")

        return True


@dataclass
class EngineConfig:
    """Global engine configuration."""
    comfyui_url: str = get_env("COMFYUI_URL", "http://127.0.0.1:8188")
    workflows_dir: Path = field(default_factory=lambda: Path(get_env("WORKFLOWS_DIR", "workflows")))
    outputs_dir: Path = field(default_factory=lambda: Path(get_env("OUTPUTS_DIR", "outputs")))
    default_timeout: int = get_env_int("DEFAULT_TIMEOUT", 1800)  # 30 minutes
    poll_interval: int = get_env_int("POLL_INTERVAL", 5)
    max_retries: int = get_env_int("MAX_RETRIES", 3)
    log_level: str = get_env("LOG_LEVEL", "INFO")

    def __post_init__(self):
        self.workflows_dir = Path(self.workflows_dir)
        self.outputs_dir = Path(self.outputs_dir)
        self.workflows_dir.mkdir(parents=True, exist_ok=True)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)


# Default configurations for different workflow types
DEFAULT_VIDEO_CONFIG = VideoConfig(
    prompt="",
    duration=5.0,
    fps=24,
    width=1280,
    height=704,
    steps=20,
    cfg=5.0,
)

DEFAULT_IMAGE_CONFIG = ImageConfig(
    prompt="",
    width=1024,
    height=1024,
    steps=20,
    cfg=7.0,
)