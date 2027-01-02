"""
comfyui/
========

ComfyUI integration layer — Phase 5 complete.

All HTTP communication with a locally running ComfyUI instance is
isolated in this package. No other module constructs HTTP requests directly.

Exports
-------
ComfyUIClient      — Full HTTP client (submit, queue, history, download, upload)
ComfyUIConnection  — Lightweight health / availability checker
QueueManager       — Polls queue until a job completes or times out
HistoryManager     — Parses history responses to find output files

ComfyUI default address: http://127.0.0.1:8188
Override via COMFYUI_BASE_URL in .env.
"""

from comfyui.client import ComfyUIClient
from comfyui.connection import ComfyUIConnection
from comfyui.queue_manager import QueueManager
from comfyui.history import HistoryManager

__all__ = [
    "ComfyUIClient",
    "ComfyUIConnection",
    "QueueManager",
    "HistoryManager",
]
