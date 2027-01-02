"""
video_engine/generation_manager.py
====================================

Generation job lifecycle management.

Submits a fully-built ComfyUI workflow payload, polls until the job
completes or times out, and returns a GenerationResult with the
ComfyUI prompt_id and output file list populated.

It does NOT:
  - Build workflow payloads         (WorkflowManager)
  - Download or validate outputs    (OutputManager)
"""

from __future__ import annotations

import time
import uuid
from typing import Optional

from video_engine.config import settings
from video_engine.logger import get_logger
from video_engine.models import GenerationResult, GenerationStatus

log = get_logger(__name__)


class GenerationManager:
    """
    Manages the lifecycle of a single ComfyUI generation job.

    Parameters
    ----------
    comfyui_client:
        Initialised ComfyUIClient.
    max_retries:
        How many times to retry a *submission* failure before giving up.
        Queue polling failures are not retried — they surface immediately.
    poll_interval:
        Seconds between queue-status polls. Defaults to settings value.
    timeout:
        Maximum seconds to wait for completion. Defaults to settings value.
    """

    def __init__(
        self,
        comfyui_client,
        max_retries: Optional[int] = None,
        poll_interval: Optional[float] = None,
        timeout: Optional[int] = None,
    ) -> None:
        self._client = comfyui_client
        self._max_retries = max_retries if max_retries is not None else settings.comfyui_max_retries
        self._poll_interval = poll_interval or settings.comfyui_poll_interval
        self._timeout = timeout or settings.comfyui_timeout
        log.debug(
            "GenerationManager ready | retries=%d | poll=%.1fs | timeout=%ds",
            self._max_retries,
            self._poll_interval,
            self._timeout,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def submit_and_wait(
        self,
        workflow_payload: dict,
        job_id: str,
        scene_id: Optional[int] = None,
        project_id: Optional[str] = None,
    ) -> GenerationResult:
        """
        Submit a workflow to ComfyUI and block until it completes.

        Parameters
        ----------
        workflow_payload:
            Dict with keys "prompt" (workflow) and "client_id".
            Produced by WorkflowManager.build_*_payload().
        job_id:
            Internal UUID for this job (used in logging and result).
        scene_id:
            Optional scene index for multi-scene jobs.
        project_id:
            Optional project identifier for multi-scene jobs.

        Returns
        -------
        GenerationResult
            status=COMPLETED with comfyui_prompt_id and output_files set,
            or status=FAILED with error populated.
        """
        result = GenerationResult(
            job_id=job_id,
            scene_id=scene_id,
            project_id=project_id,
            status=GenerationStatus.PENDING,
        )

        # --- Submit with retry ---
        prompt_id = self._submit_with_retry(workflow_payload, job_id, result)
        if result.status == GenerationStatus.FAILED:
            return result

        result.comfyui_prompt_id = prompt_id
        result.status = GenerationStatus.RUNNING
        log.info("Job running | job_id=%s | prompt_id=%s", job_id, prompt_id)

        # --- Poll until complete ---
        start = time.monotonic()
        history = self._wait_for_completion(prompt_id, job_id, result)
        if result.status == GenerationStatus.FAILED:
            return result

        elapsed = time.monotonic() - start
        result.generation_time_seconds = round(elapsed, 2)

        # --- Extract output file list from history ---
        output_files = self._client.get_output_files(prompt_id)
        if not output_files:
            result.status = GenerationStatus.FAILED
            result.error = (
                f"Job completed but no output files found in history "
                f"(prompt_id={prompt_id}). "
                "Check ComfyUI logs for output node errors."
            )
            log.error(result.error)
            return result

        # Store first video file info for OutputManager to use
        result.status = GenerationStatus.COMPLETED
        # Attach the raw file list as a temporary attribute for OutputManager
        # (GenerationResult itself only stores the final local path)
        result._comfyui_output_files = output_files  # type: ignore[attr-defined]

        log.info(
            "Job completed | job_id=%s | time=%.1fs | files=%d",
            job_id,
            elapsed,
            len(output_files),
        )
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _submit_with_retry(
        self,
        workflow_payload: dict,
        job_id: str,
        result: GenerationResult,
    ) -> Optional[str]:
        """
        Submit the workflow to ComfyUI, retrying on transient connection errors.

        Returns the prompt_id on success, or None if all retries exhausted.
        Mutates result.status / result.error on failure.
        """
        last_error: Optional[Exception] = None

        for attempt in range(1, self._max_retries + 2):  # +2: 1 initial + N retries
            try:
                prompt_id = self._client.submit_prompt(
                    workflow=workflow_payload["prompt"],
                    client_id=workflow_payload.get("client_id", str(uuid.uuid4())),
                )
                if attempt > 1:
                    log.info("Submission succeeded on attempt %d | job_id=%s", attempt, job_id)
                return prompt_id

            except ConnectionError as exc:
                last_error = exc
                if attempt <= self._max_retries:
                    wait = attempt * 2.0
                    log.warning(
                        "Submission failed (attempt %d/%d) | job_id=%s | "
                        "retrying in %.0fs | error: %s",
                        attempt,
                        self._max_retries + 1,
                        job_id,
                        wait,
                        exc,
                    )
                    time.sleep(wait)
                else:
                    break

            except (ValueError, RuntimeError) as exc:
                # Non-retryable: bad workflow or ComfyUI error response
                result.status = GenerationStatus.FAILED
                result.error = f"Workflow submission error: {exc}"
                log.error("Non-retryable submission failure | job_id=%s | %s", job_id, exc)
                return None

        result.status = GenerationStatus.FAILED
        result.error = (
            f"ComfyUI unreachable after {self._max_retries + 1} attempt(s): {last_error}"
        )
        log.error("All submission attempts failed | job_id=%s | %s", job_id, last_error)
        return None

    def _wait_for_completion(
        self,
        prompt_id: str,
        job_id: str,
        result: GenerationResult,
    ) -> Optional[dict]:
        """
        Poll the queue until the job finishes or the timeout elapses.

        Returns the history dict on success, or None on timeout/error.
        Mutates result.status / result.error on failure.
        """
        from comfyui.queue_manager import QueueManager

        qm = QueueManager(
            self._client,
            poll_interval=self._poll_interval,
            timeout=self._timeout,
        )

        try:
            history = qm.wait_for_completion(prompt_id)
            return history
        except TimeoutError as exc:
            result.status = GenerationStatus.FAILED
            result.error = str(exc)
            log.error("Job timed out | job_id=%s | prompt_id=%s", job_id, prompt_id)
            return None
        except RuntimeError as exc:
            result.status = GenerationStatus.FAILED
            result.error = f"ComfyUI execution error: {exc}"
            log.error(
                "Job execution error | job_id=%s | prompt_id=%s | %s",
                job_id,
                prompt_id,
                exc,
            )
            return None
        except ConnectionError as exc:
            result.status = GenerationStatus.FAILED
            result.error = f"ComfyUI connection lost during generation: {exc}"
            log.error(
                "Connection lost during polling | job_id=%s | %s", job_id, exc
            )
            return None
