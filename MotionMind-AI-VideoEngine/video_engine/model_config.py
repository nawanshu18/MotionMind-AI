"""
video_engine/model_config.py
=============================

Selected model configuration — established in Phase 3.

This file records the model selection decision and the parameters
that the WorkflowManager (Phase 6) and generation pipeline (Phase 8/9)
will use to build and validate ComfyUI workflow payloads.

Decision summary
----------------
Primary model:   Wan 2.2 TI2V-5B   (requires >=10 GB VRAM)
Fallback model:  Wan 2.1 T2V-1.3B  (requires ~8.19 GB VRAM)

Both are Apache 2.0 licensed. Neither requires download until Phase 6
and GPU access is confirmed.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class ModelProfile:
    """
    Static description of a supported generation model.

    Used by WorkflowManager to validate that workflow parameters
    are within the model's supported range.
    """
    name: str
    hf_repo: str
    licence: str
    vram_min_gb: float
    ram_min_gb: float
    download_size_gb: float
    max_width: int
    max_height: int
    supported_fps: list[int]
    supports_t2v: bool
    supports_i2v: bool
    default_workflow_t2v: Optional[str]  # filename in workflows/
    default_workflow_i2v: Optional[str]
    notes: str = ""


# ---------------------------------------------------------------------------
# Supported model profiles
# ---------------------------------------------------------------------------

WAN22_TI2V_5B = ModelProfile(
    name="Wan 2.2 TI2V-5B",
    hf_repo="Wan-AI/Wan2.2-TI2V-5B",
    licence="Apache 2.0",
    vram_min_gb=10.0,
    ram_min_gb=16.0,
    download_size_gb=10.0,
    max_width=1280,
    max_height=720,
    supported_fps=[24],
    supports_t2v=True,
    supports_i2v=True,
    default_workflow_t2v="wan22_ti2v_5b_t2v_1280x704.json",
    default_workflow_i2v="wan22_ti2v_5b_i2v_1280x704.json",
    notes=(
        "Primary model (T2V + I2V, 720p@24fps, Apache 2.0). "
        "Requires >=10 GB VRAM. Structural workflow files are provided for "
        "T2V and I2V. Live ComfyUI compatibility, inference, and MP4 output "
        "have NOT been verified."
    ),
)

WAN21_T2V_1B3 = ModelProfile(
    name="Wan 2.1 T2V-1.3B",
    hf_repo="Wan-AI/Wan2.1-T2V-1.3B",
    licence="Apache 2.0",
    vram_min_gb=8.19,
    ram_min_gb=16.0,
    download_size_gb=2.5,
    max_width=832,
    max_height=480,
    supported_fps=[16],
    supports_t2v=True,
    supports_i2v=False,
    default_workflow_t2v="wan21_t2v_1b3_832x480.json",
    default_workflow_i2v=None,
    notes=(
        "Fallback model for 8 GB VRAM GPUs. T2V only — no image-to-video. "
        "480p@16fps. Confirmed 8.19 GB VRAM per official model card. "
        "Workflow file: wan21_t2v_1b3_832x480.json (validated against official "
        "ComfyUI examples). Real generation NOT tested."
    ),
)

# Registry of all supported models
ALL_MODELS: dict[str, ModelProfile] = {
    "wan22_ti2v_5b": WAN22_TI2V_5B,
    "wan21_t2v_1b3": WAN21_T2V_1B3,
}

# ---------------------------------------------------------------------------
# Active model selection
# ---------------------------------------------------------------------------

# Wan 2.1 remains active by explicit configuration. Wan 2.2 has separate
# workflow defaults and is not promoted to active until live testing is done.
ACTIVE_MODEL_KEY: str = "wan21_t2v_1b3"
ACTIVE_MODEL: ModelProfile = ALL_MODELS[ACTIVE_MODEL_KEY]

# ---------------------------------------------------------------------------
# Resolution presets compatible with the active model
# ---------------------------------------------------------------------------

# These are the resolution/fps combinations the active model actually supports.
# The engine will use these to clamp or validate generation requests.
RESOLUTION_PRESETS: dict[str, dict] = {
    "480p": {"width": 832, "height": 480, "fps": 16},   # Wan 2.1 T2V
    "720p": {"width": 1280, "height": 720, "fps": 24},  # TI2V-5B only
}

DEFAULT_RESOLUTION_PRESET: str = "480p"


def get_active_model() -> ModelProfile:
    """Return the currently configured active model profile."""
    return ACTIVE_MODEL


def get_model(key: str) -> ModelProfile:
    """Return a model profile by key. Raises KeyError for unknown models."""
    if key not in ALL_MODELS:
        raise KeyError(
            f"Unknown model key '{key}'. "
            f"Available: {list(ALL_MODELS.keys())}"
        )
    return ALL_MODELS[key]


def validate_resolution(width: int, height: int, model: Optional[ModelProfile] = None) -> list[str]:
    """
    Check whether the requested resolution is within the model's supported range.

    Returns a list of warning strings. Empty list means no issues.
    """
    m = model or ACTIVE_MODEL
    warnings = []
    if width > m.max_width:
        warnings.append(
            f"Requested width {width}px exceeds {m.name} maximum of {m.max_width}px."
        )
    if height > m.max_height:
        warnings.append(
            f"Requested height {height}px exceeds {m.name} maximum of {m.max_height}px."
        )
    return warnings
