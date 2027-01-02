"""
video_engine/logger.py
======================

Centralised logging setup for the Video Engine.

All modules obtain their logger from here so that log format
and level are consistent across the entire engine.

Usage
-----
    from video_engine.logger import get_logger

    log = get_logger(__name__)
    log.info("Generation started")
    log.error("Generation failed: %s", error_message)
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional


def get_logger(name: str, log_file: Optional[str] = None, level: Optional[str] = None) -> logging.Logger:
    """
    Return a configured logger for the given module name.

    On first call the root 'video_engine' logger is configured with a
    StreamHandler. Subsequent calls for child loggers inherit its settings.

    Parameters
    ----------
    name:
        Typically ``__name__`` of the calling module.
    log_file:
        Optional path to write log output to a file in addition to stderr.
    level:
        Override log level string. If None, reads from settings or defaults to INFO.
    """
    # Avoid circular import by importing settings lazily
    try:
        from video_engine.config import settings as _settings
        _level = level or _settings.log_level
        _log_file = log_file or (_settings.log_file if _settings.log_file else None)
    except Exception:
        # Fallback if config is not yet initialised (e.g. during initial import)
        _level = level or "INFO"
        _log_file = log_file

    logger = logging.getLogger(name)

    # Only configure the root video_engine logger once
    root_logger = logging.getLogger("video_engine")
    if not root_logger.handlers:
        _configure_root_logger(root_logger, _level, _log_file)

    return logger


def _configure_root_logger(
    root_logger: logging.Logger,
    level: str,
    log_file: Optional[str],
) -> None:
    """Configure handlers and formatter on the root video_engine logger."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger.setLevel(numeric_level)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(numeric_level)
    root_logger.addHandler(console_handler)

    # File handler (optional)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        file_handler.setLevel(numeric_level)
        root_logger.addHandler(file_handler)

    # Prevent log records from propagating to the root Python logger
    root_logger.propagate = False
