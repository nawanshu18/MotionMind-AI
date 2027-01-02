"""
comfyui/connection.py
=====================

ComfyUI connection health checking.

Documented ComfyUI endpoints used
-----------------------------------
GET /system_stats  — Health check; returns OS, RAM, GPU info.
GET /object_info   — Returns all node types and their input options,
                     including which model files are available.
"""

from __future__ import annotations

from typing import Optional

import httpx

from video_engine.config import settings
from video_engine.logger import get_logger

log = get_logger(__name__)


class ComfyUIConnection:
    """
    Checks whether a local ComfyUI instance is reachable and healthy.

    Usage
    -----
        conn = ComfyUIConnection()
        if conn.is_available():
            stats = conn.get_system_stats()
            print(stats["devices"])
        else:
            print("ComfyUI not reachable at", conn.base_url)
    """

    def __init__(self, base_url: Optional[str] = None, timeout: int = 10) -> None:
        self.base_url = (base_url or settings.comfyui_base_url).rstrip("/")
        self.timeout = timeout
        log.debug("ComfyUIConnection targeting: %s", self.base_url)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def is_available(self) -> bool:
        """
        Return True if ComfyUI responds on GET /system_stats.

        Returns False on connection error, timeout, or non-200 response.
        Never raises — safe to call as a pre-flight check.
        """
        try:
            resp = httpx.get(
                f"{self.base_url}/system_stats",
                timeout=self.timeout,
            )
            available = resp.status_code == 200
            if available:
                log.info("ComfyUI reachable at %s", self.base_url)
            else:
                log.warning(
                    "ComfyUI returned HTTP %d at %s",
                    resp.status_code,
                    self.base_url,
                )
            return available
        except httpx.ConnectError:
            log.warning(
                "ComfyUI not reachable at %s — connection refused. "
                "Is ComfyUI running?",
                self.base_url,
            )
            return False
        except httpx.TimeoutException:
            log.warning(
                "ComfyUI timed out at %s after %ds",
                self.base_url,
                self.timeout,
            )
            return False
        except Exception as exc:
            log.warning("ComfyUI availability check failed: %s", exc)
            return False

    def get_system_stats(self) -> dict:
        """
        GET /system_stats — system and GPU information.

        Returns a dict with keys:
          system:
            os, ram_total, ram_free, disk_usage, ...
          devices:
            list of {name, type, index, vram_total, vram_free, ...}

        Raises
        ------
        ConnectionError
            If ComfyUI is not reachable.
        RuntimeError
            If the response cannot be parsed as JSON.
        """
        url = f"{self.base_url}/system_stats"
        log.debug("GET %s", url)
        try:
            resp = httpx.get(url, timeout=self.timeout)
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot connect to ComfyUI at {self.base_url}. "
                "Ensure ComfyUI is running."
            )
        except httpx.TimeoutException:
            raise ConnectionError(
                f"ComfyUI timed out at {self.base_url} after {self.timeout}s."
            )

        if resp.status_code != 200:
            raise RuntimeError(
                f"GET /system_stats returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        try:
            data = resp.json()
        except Exception as exc:
            raise RuntimeError(f"Could not parse /system_stats response as JSON: {exc}")

        log.debug("system_stats: %s", data)
        return data

    def get_object_info(self) -> dict:
        """
        GET /object_info — all node types and their available inputs.

        This is a large response (~2–10 MB) that describes every node
        ComfyUI knows about, including which model files are on disk.

        Raises
        ------
        ConnectionError
            If ComfyUI is not reachable.
        """
        url = f"{self.base_url}/object_info"
        log.debug("GET %s (may be slow — large response)", url)
        try:
            resp = httpx.get(url, timeout=30)
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot connect to ComfyUI at {self.base_url}."
            )
        except httpx.TimeoutException:
            raise ConnectionError(
                f"GET /object_info timed out — ComfyUI may still be loading."
            )

        if resp.status_code != 200:
            raise RuntimeError(
                f"GET /object_info returned HTTP {resp.status_code}"
            )

        return resp.json()

    def get_available_models(self) -> list[str]:
        """
        Return a list of model checkpoint filenames ComfyUI has on disk.

        Parses /object_info looking for CheckpointLoaderSimple inputs,
        which lists all .safetensors / .ckpt files in the checkpoints folder.

        Returns an empty list if the node type is not found or ComfyUI
        is not reachable.
        """
        try:
            info = self.get_object_info()
        except (ConnectionError, RuntimeError) as exc:
            log.warning("Could not retrieve model list: %s", exc)
            return []

        # ComfyUI registers checkpoint loader inputs under this node type
        loader = info.get("CheckpointLoaderSimple", {})
        inputs = loader.get("input", {}).get("required", {})
        ckpt_inputs = inputs.get("ckpt_name", [])

        # ckpt_name value is [["model_a.safetensors", "model_b.ckpt", ...], ...]
        if ckpt_inputs and isinstance(ckpt_inputs[0], list):
            models = ckpt_inputs[0]
            log.info("ComfyUI has %d checkpoint(s) available", len(models))
            return models

        return []

    def get_gpu_info(self) -> list[dict]:
        """
        Return GPU device info from /system_stats.

        Each dict contains: name, type, index, vram_total, vram_free, torch_vram_total, torch_vram_free
        Returns empty list if ComfyUI is unreachable or reports no devices.
        """
        try:
            stats = self.get_system_stats()
        except (ConnectionError, RuntimeError) as exc:
            log.warning("Could not get GPU info: %s", exc)
            return []

        return stats.get("devices", [])
