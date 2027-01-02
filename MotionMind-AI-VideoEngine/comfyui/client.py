"""
comfyui/client.py
=================

High-level synchronous Python client for the ComfyUI HTTP API.

All HTTP communication with ComfyUI goes through this class.
No other module constructs HTTP requests directly.

Documented ComfyUI API endpoints used
---------------------------------------
POST /prompt
    Submit a workflow for execution.
    Body:    {"prompt": <workflow_dict>, "client_id": <str>}
    Returns: {"prompt_id": <str>, "number": <int>, "node_errors": {}}

GET  /queue
    Current queue state.
    Returns: {"queue_running": [...], "queue_pending": [...]}

GET  /history/{prompt_id}
    Execution history for a completed job.
    Returns the full history entry with output filenames per node.

GET  /view?filename=<name>&subfolder=<sub>&type=output
    Download a generated output file as binary.

POST /upload/image
    Upload an input image for image-to-video generation.
    Body:    multipart/form-data — field "image" (file), field "type" = "input"
    Returns: {"name": <stored_filename>, "subfolder": "", "type": "input"}

GET  /system_stats
    System and GPU information. Used as health-check endpoint.

GET  /object_info
    All installed node types and their available input options.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

import httpx

from video_engine.config import settings
from video_engine.logger import get_logger

log = get_logger(__name__)


class ComfyUIClient:
    """
    Synchronous HTTP client for the ComfyUI API.

    Manages a persistent httpx.Client connection pool for efficiency.
    Always call close() when done, or use as a context manager:

        with ComfyUIClient() as client:
            prompt_id = client.submit_prompt(workflow, client_id)

    Parameters
    ----------
    base_url:
        ComfyUI base address. Defaults to COMFYUI_BASE_URL in settings.
    timeout:
        Timeout in seconds for individual HTTP requests.
        Does NOT control total generation time — that is handled by
        QueueManager with its own polling loop.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: int = 30,
    ) -> None:
        self.base_url = (base_url or settings.comfyui_base_url).rstrip("/")
        self.timeout = timeout
        self._http: Optional[httpx.Client] = None
        log.debug("ComfyUIClient targeting: %s", self.base_url)

    # ------------------------------------------------------------------
    # Context manager support
    # ------------------------------------------------------------------

    def __enter__(self) -> "ComfyUIClient":
        self._ensure_client()
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def _ensure_client(self) -> httpx.Client:
        """Lazily initialise the httpx client on first use."""
        if self._http is None or self._http.is_closed:
            self._http = httpx.Client(
                base_url=self.base_url,
                timeout=self.timeout,
                follow_redirects=True,
            )
        return self._http

    # ------------------------------------------------------------------
    # Connection / health
    # ------------------------------------------------------------------

    def check_connection(self) -> bool:
        """
        Return True if ComfyUI responds on GET /system_stats.

        Safe to call as a pre-flight check — never raises.
        """
        try:
            client = self._ensure_client()
            resp = client.get("/system_stats")
            ok = resp.status_code == 200
            if ok:
                log.info("ComfyUI connection OK at %s", self.base_url)
            else:
                log.warning("ComfyUI /system_stats returned HTTP %d", resp.status_code)
            return ok
        except Exception as exc:
            log.warning("ComfyUI not reachable: %s", exc)
            return False

    def get_system_stats(self) -> dict:
        """
        GET /system_stats

        Returns system and GPU information dict.

        Raises
        ------
        ConnectionError  — ComfyUI not reachable.
        RuntimeError     — Unexpected response or parse failure.
        """
        return self._get_json("/system_stats")

    # ------------------------------------------------------------------
    # Workflow submission
    # ------------------------------------------------------------------

    def submit_prompt(self, workflow: dict, client_id: Optional[str] = None) -> str:
        """
        POST /prompt — queue a workflow for execution.

        Parameters
        ----------
        workflow:
            Fully parameterised ComfyUI workflow dict (API format).
        client_id:
            UUID string identifying this client session. A new UUID is
            generated if not supplied.

        Returns
        -------
        str
            The prompt_id assigned by ComfyUI. Use this to poll /queue
            and /history.

        Raises
        ------
        ConnectionError  — ComfyUI not reachable.
        RuntimeError     — ComfyUI returned an error or node_errors are present.
        ValueError       — workflow dict is empty or malformed.
        """
        if not workflow:
            raise ValueError("workflow dict must not be empty")

        if client_id is None:
            client_id = str(uuid.uuid4())

        payload = {"prompt": workflow, "client_id": client_id}

        log.debug("POST /prompt | client_id=%s | nodes=%d", client_id, len(workflow))

        try:
            client = self._ensure_client()
            resp = client.post("/prompt", json=payload)
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot connect to ComfyUI at {self.base_url}. "
                "Ensure ComfyUI is running before submitting generation jobs."
            )
        except httpx.TimeoutException:
            raise ConnectionError(
                f"POST /prompt timed out after {self.timeout}s."
            )

        if resp.status_code != 200:
            raise RuntimeError(
                f"POST /prompt returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        try:
            data = resp.json()
        except Exception as exc:
            raise RuntimeError(f"Could not parse /prompt response: {exc}")

        # ComfyUI returns node_errors when a workflow has invalid node connections
        node_errors = data.get("node_errors", {})
        if node_errors:
            raise RuntimeError(
                f"ComfyUI reported workflow node errors: {node_errors}"
            )

        prompt_id = data.get("prompt_id")
        if not prompt_id:
            raise RuntimeError(
                f"ComfyUI /prompt response missing prompt_id: {data}"
            )

        log.info("Workflow queued | prompt_id=%s | queue_pos=%s",
                 prompt_id, data.get("number", "?"))
        return prompt_id

    # ------------------------------------------------------------------
    # Queue monitoring
    # ------------------------------------------------------------------

    def get_queue(self) -> dict:
        """
        GET /queue — retrieve current queue state.

        Returns
        -------
        dict with keys:
            queue_running: list of currently executing jobs
            queue_pending: list of queued jobs not yet started
        """
        return self._get_json("/queue")

    def is_job_complete(self, prompt_id: str) -> bool:
        """
        Return True if prompt_id is no longer running or pending.

        A job is complete when it does not appear in either
        queue_running or queue_pending. It may have succeeded or failed —
        check /history to distinguish.
        """
        try:
            queue = self.get_queue()
        except (ConnectionError, RuntimeError) as exc:
            log.warning("Could not check queue status: %s", exc)
            return False

        running = queue.get("queue_running", [])
        pending = queue.get("queue_pending", [])

        # Each queue entry is a list; prompt_id is at index 1
        for entry in running + pending:
            if isinstance(entry, list) and len(entry) > 1:
                if entry[1] == prompt_id:
                    return False
            elif isinstance(entry, dict):
                if entry.get("prompt_id") == prompt_id:
                    return False

        return True

    # ------------------------------------------------------------------
    # History and output discovery
    # ------------------------------------------------------------------

    def get_history(self, prompt_id: str) -> dict:
        """
        GET /history/{prompt_id}

        Returns the full history entry for a completed job, including
        all output filenames produced by each node.

        Raises
        ------
        KeyError    — prompt_id not found in history (job not yet complete).
        ConnectionError / RuntimeError — network or parse issues.
        """
        data = self._get_json(f"/history/{prompt_id}")

        if prompt_id not in data:
            raise KeyError(
                f"prompt_id '{prompt_id}' not found in ComfyUI history. "
                "The job may not have completed yet."
            )

        return data[prompt_id]

    def get_output_files(self, prompt_id: str) -> list[dict]:
        """
        Parse the history entry for a completed job and return all output files.

        Returns
        -------
        list[dict]
            Each dict: {"filename": str, "subfolder": str, "type": str}
            Type is typically "output".

        Returns empty list if no output files are found.
        """
        try:
            history = self.get_history(prompt_id)
        except KeyError as exc:
            log.warning("get_output_files: %s", exc)
            return []

        outputs = history.get("outputs", {})
        files = []

        for node_id, node_output in outputs.items():
            # ComfyUI stores video outputs under "videos" key
            for video in node_output.get("videos", []):
                files.append({
                    "filename": video.get("filename", ""),
                    "subfolder": video.get("subfolder", ""),
                    "type": video.get("type", "output"),
                })
            # Some nodes use "images" key for frames
            for image in node_output.get("images", []):
                files.append({
                    "filename": image.get("filename", ""),
                    "subfolder": image.get("subfolder", ""),
                    "type": image.get("type", "output"),
                })

        log.debug("Found %d output file(s) for prompt_id=%s", len(files), prompt_id)
        return files

    # ------------------------------------------------------------------
    # File operations
    # ------------------------------------------------------------------

    def download_output(
        self,
        filename: str,
        subfolder: str,
        save_path: Path,
        file_type: str = "output",
    ) -> Path:
        """
        GET /view — download a generated output file.

        Parameters
        ----------
        filename:   Filename from the history response.
        subfolder:  Subfolder within ComfyUI's output directory.
        save_path:  Local path to write the downloaded file.
        file_type:  "output" (default) or "input".

        Returns
        -------
        Path  — the save_path after writing.

        Raises
        ------
        ConnectionError  — ComfyUI not reachable.
        RuntimeError     — Download failed or file was empty.
        """
        params = {"filename": filename, "subfolder": subfolder, "type": file_type}
        log.info("Downloading output: %s -> %s", filename, save_path)

        try:
            client = self._ensure_client()
            # Use streaming for potentially large video files
            with client.stream("GET", "/view", params=params) as resp:
                if resp.status_code != 200:
                    raise RuntimeError(
                        f"GET /view returned HTTP {resp.status_code} "
                        f"for file '{filename}'"
                    )
                save_path.parent.mkdir(parents=True, exist_ok=True)
                with open(save_path, "wb") as f:
                    for chunk in resp.iter_bytes(chunk_size=8192):
                        f.write(chunk)
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot connect to ComfyUI at {self.base_url} to download output."
            )
        except httpx.TimeoutException:
            raise ConnectionError(
                f"Download of '{filename}' timed out after {self.timeout}s."
            )

        if not save_path.exists() or save_path.stat().st_size == 0:
            raise RuntimeError(
                f"Downloaded file is missing or empty: {save_path}"
            )

        log.info(
            "Downloaded %s -> %s (%.1f KB)",
            filename,
            save_path,
            save_path.stat().st_size / 1024,
        )
        return save_path

    def upload_image(self, image_path: Path) -> str:
        """
        POST /upload/image — upload an input image for image-to-video generation.

        Parameters
        ----------
        image_path:  Path to the local image file (.png, .jpg, .webp, etc.)

        Returns
        -------
        str
            The stored filename as assigned by ComfyUI.
            Use this name when referencing the image in a workflow node.

        Raises
        ------
        FileNotFoundError  — image_path does not exist.
        ConnectionError    — ComfyUI not reachable.
        RuntimeError       — Upload failed.
        """
        if not image_path.exists():
            raise FileNotFoundError(f"Input image not found: {image_path}")

        log.info("Uploading image to ComfyUI: %s", image_path.name)

        try:
            client = self._ensure_client()
            with open(image_path, "rb") as f:
                resp = client.post(
                    "/upload/image",
                    files={"image": (image_path.name, f, "image/png")},
                    data={"type": "input", "overwrite": "true"},
                )
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot connect to ComfyUI at {self.base_url} to upload image."
            )
        except httpx.TimeoutException:
            raise ConnectionError(
                f"Image upload timed out after {self.timeout}s."
            )

        if resp.status_code != 200:
            raise RuntimeError(
                f"POST /upload/image returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        try:
            data = resp.json()
        except Exception as exc:
            raise RuntimeError(f"Could not parse upload response: {exc}")

        stored_name = data.get("name")
        if not stored_name:
            raise RuntimeError(
                f"Upload response missing 'name' field: {data}"
            )

        log.info("Image uploaded as: %s", stored_name)
        return stored_name

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_json(self, path: str) -> dict:
        """
        Make a GET request and return parsed JSON.

        Raises ConnectionError or RuntimeError on failure.
        """
        url = f"{self.base_url}{path}"
        log.debug("GET %s", url)
        try:
            client = self._ensure_client()
            resp = client.get(path)
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot connect to ComfyUI at {self.base_url}."
            )
        except httpx.TimeoutException:
            raise ConnectionError(
                f"GET {path} timed out after {self.timeout}s."
            )

        if resp.status_code != 200:
            raise RuntimeError(
                f"GET {path} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        try:
            return resp.json()
        except Exception as exc:
            raise RuntimeError(f"Could not parse response from {path}: {exc}")

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying HTTP client connection pool."""
        if self._http is not None and not self._http.is_closed:
            self._http.close()
            log.debug("ComfyUIClient HTTP connection pool closed.")

    def __del__(self) -> None:
        """Ensure the client is closed on garbage collection."""
        try:
            self.close()
        except Exception:
            pass
