"""
video_engine/config.py
======================

Centralised configuration for the Video Engine.

All settings are loaded from environment variables (via .env file).
Defaults are conservative values suitable for mid-range hardware.

Usage
-----
    from video_engine.config import settings

    print(settings.comfyui_base_url)
    print(settings.output_dir)
"""

from __future__ import annotations

from pathlib import Path

from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve the project root (two levels up from this file: video_engine/ -> project root)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class VideoEngineSettings(BaseSettings):
    """
    All configuration values for the Video Engine.

    Values are read from environment variables first, then from a .env
    file in the project root, then the defaults defined here.
    """

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- ComfyUI connection ---
    comfyui_base_url: str = Field(
        default="http://127.0.0.1:8188",
        description="Base URL of the locally running ComfyUI instance.",
    )
    comfyui_timeout: int = Field(
        default=600,
        description="Maximum seconds to wait for a generation job.",
    )
    comfyui_max_retries: int = Field(
        default=3,
        description="Maximum retry attempts for a failed generation.",
    )
    comfyui_poll_interval: float = Field(
        default=2.0,
        description="Seconds between generation status polls.",
    )

    # --- Directories ---
    output_dir: Path = Field(
        default=_PROJECT_ROOT / "outputs",
        description="Directory where generated videos are saved.",
    )
    input_dir: Path = Field(
        default=_PROJECT_ROOT / "inputs",
        description="Directory for input images.",
    )
    workflow_dir: Path = Field(
        default=_PROJECT_ROOT / "workflows",
        description="Directory containing ComfyUI workflow JSON files.",
    )

    # --- Generation defaults ---
    default_width: int = Field(default=832)
    default_height: int = Field(default=480)
    default_fps: int = Field(default=16)
    default_duration: float = Field(default=5.0)
    default_seed: int = Field(default=-1)

    # --- Hardware ---
    device: str = Field(
        default="auto",
        description="'cuda', 'cpu', or 'auto' for automatic detection.",
    )
    max_vram_gb: Optional[float] = Field(
        default=None,
        description="Maximum VRAM to allocate in GB. None means no explicit limit.",
    )

    # --- Logging ---
    log_level: str = Field(default="INFO")
    log_file: str = Field(default="")

    # --- Development ---
    debug_comfyui_requests: bool = Field(default=False)
    dry_run: bool = Field(
        default=False,
        description="If True, skip actual generation (useful for pipeline testing).",
    )

    @field_validator("max_vram_gb", mode="before")
    @classmethod
    def empty_string_to_none(cls, v: object) -> object:
        """Treat an empty string from .env as None for optional float fields."""
        if isinstance(v, str) and v.strip() == "":
            return None
        return v

    @field_validator("log_file", mode="before")
    @classmethod
    def empty_log_file_to_blank(cls, v: object) -> object:
        """Treat an empty string as an empty string (no file logging)."""
        if isinstance(v, str) and v.strip() == "":
            return ""
        return v

    def ensure_directories(self) -> None:
        """Create output and input directories if they do not exist."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.input_dir.mkdir(parents=True, exist_ok=True)

    @property
    def comfyui_upload_url(self) -> str:
        return f"{self.comfyui_base_url}/upload/image"

    @property
    def comfyui_prompt_url(self) -> str:
        return f"{self.comfyui_base_url}/prompt"

    @property
    def comfyui_queue_url(self) -> str:
        return f"{self.comfyui_base_url}/queue"

    @property
    def comfyui_history_url(self) -> str:
        return f"{self.comfyui_base_url}/history"

    @property
    def comfyui_view_url(self) -> str:
        return f"{self.comfyui_base_url}/view"


# Module-level singleton — import this everywhere
settings = VideoEngineSettings()
