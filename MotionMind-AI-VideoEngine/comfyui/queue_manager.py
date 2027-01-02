"""
comfyui/queue_manager.py
=========================

ComfyUI job queue monitoring.

Polls GET /queue and GET /history to determine when a submitted
generation job has finished, enforcing a configurable timeout.
"""

from __future__ import annotations

import time
from typing import Optional

from video_engine.config import settings
from video_engine.logger import get_logger

log = get_logger(__name__)


class QueueManager:
    """
    Waits for a ComfyUI job to complete by polling the queue and history.

    Parameters
    ----------
    comfyui_client:
        An initialised ComfyUIClient instance.
    poll_interval:
        Seconds between status polls. Defaults to settings.comfyui_poll_interval.
    timeout:
        Maximum seconds to wait before raising TimeoutError.
        Defaults to settings.comfyui_timeout.
    """

    def __init__(
        self,
        comfyui_client,
        poll_interval: Optional[float] = None,
        timeout: Optional[int] = None,
    ) -> None:
        self._client = comfyui_client
        self._poll_interval = poll_interval or settings.comfyui_poll_interval
        self._timeout = timeout or settings.comfyui_timeout
        log.debug(
            "QueueManager ready | poll=%.1fs | timeout=%ds",
            self._poll_interval,
            self._timeout,
        )

    def wait_for_completion(self, prompt_id: str) -> dict:
        """
        Block until the given prompt_id completes or the timeout is reached.

        Polls GET /queue every poll_interval seconds to check whether the
        job is still running or pending. Once the job leaves the queue,
        fetches GET /history/{prompt_id} to confirm completion and retrieve
        output information.

        Parameters
        ----------
        prompt_id:
            The ID returned by ComfyUI when the workflow was submitted.

        Returns
        -------
        dict
            The history entry for the completed job, containing output
            file information for each node.

        Raises
        ------
        TimeoutError
            If the job does not complete within the configured timeout.
        RuntimeError
            If ComfyUI reports an execution error in the job history.
        ConnectionError
            If ComfyUI becomes unreachable during polling.
        """
        start = time.monotonic()
        log.info(
            "Waiting for job | prompt_id=%s | timeout=%ds",
            prompt_id,
            self._timeout,
        )

        while True:
            elapsed = time.monotonic() - start

            if elapsed > self._timeout:
                raise TimeoutError(
                    f"Generation job '{prompt_id}' did not complete within "
                    f"{self._timeout}s. "
                    "Consider increasing COMFYUI_TIMEOUT in .env for longer videos."
                )

            # Check if job has left the queue
            if self._client.is_job_complete(prompt_id):
                log.debug(
                    "Job left queue after %.1fs | prompt_id=%s",
                    elapsed,
                    prompt_id,
                )
                break

            remaining = self._timeout - elapsed
            log.debug(
                "Job still queued | prompt_id=%s | elapsed=%.0fs | remaining=%.0fs",
                prompt_id,
                elapsed,
                remaining,
            )
            time.sleep(self._poll_interval)

        # Fetch the history entry
        try:
            history = self._client.get_history(prompt_id)
        except KeyError:
            # History not immediately available after leaving queue — retry once
            time.sleep(1.0)
            history = self._client.get_history(prompt_id)

        # Check for execution errors reported by ComfyUI
        status = history.get("status", {})
        if not status.get("completed", False):
            messages = status.get("messages", [])
            error_messages = [
                str(m) for m in messages
                if isinstance(m, (list, dict)) and
                ("error" in str(m).lower() or "exception" in str(m).lower())
            ]
            if error_messages:
                raise RuntimeError(
                    f"ComfyUI reported execution errors for job '{prompt_id}': "
                    f"{error_messages[:3]}"
                )

        total_time = time.monotonic() - start
        log.info(
            "Job completed | prompt_id=%s | time=%.1fs",
            prompt_id,
            total_time,
        )
        return history

    def get_queue_position(self, prompt_id: str) -> Optional[int]:
        """
        Return the 0-based queue position for a pending job.

        Returns None if the job is not found in the pending queue
        (either running, completed, or not submitted).
        """
        try:
            queue = self._client.get_queue()
        except (ConnectionError, RuntimeError):
            return None

        pending = queue.get("queue_pending", [])
        for i, entry in enumerate(pending):
            if isinstance(entry, list) and len(entry) > 1:
                if entry[1] == prompt_id:
                    return i
            elif isinstance(entry, dict):
                if entry.get("prompt_id") == prompt_id:
                    return i
        return None
