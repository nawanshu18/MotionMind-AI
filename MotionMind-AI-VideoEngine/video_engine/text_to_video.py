"""
video_engine/text_to_video.py
==============================

Text-to-video generation pipeline — Phase 8.

Thin pipeline class that coordinates WorkflowManager, GenerationManager,
and OutputManager for a single text-to-video job. VideoEngine calls this
internally; external callers should use VideoEngine.generate_video().

Pipeline
--------
1. Build ComfyUI payload via WorkflowManager
2. Submit and wait via GenerationManager
3. Download and validate via OutputManager
4. Return GenerationResult with output_path and verified metadata
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

from video_engine.logger import get_logger
from video_engine.models import (
    GenerationMode,
    GenerationRequest,
    GenerationResult,
    GenerationStatus,
)

log = get_logger(__name__)


class TextToVideoGenerator:
    """
    Executes the text-to-video pipeline for a single request.

    Instantiated by VideoEngine. Not intended for direct external use.

    Parameters
    ----------
    workflow_manager:   WorkflowManager instance.
    generation_manager: GenerationManager instance.
    output_manager:     OutputManager instance.
    """

    def __init__(self, workflow_manager, generation_manager, output_manager) -> None:
        self._wm = workflow_manager
        self._gm = generation_manager
        self._om = output_manager
        log.debug("TextToVideoGenerator initialised.")

    def generate(
        self,
        request: GenerationRequest,
        job_id: Optional[str] = None,
        scene_id: Optional[int] = None,
        project_id: Optional[str] = None,
    ) -> GenerationResult:
        """
        Execute the full text-to-video pipeline.

        Parameters
        ----------
        request:    Validated GenerationRequest.
        job_id:     UUID string; generated if not supplied.
        scene_id:   Scene index for multi-scene jobs.
        project_id: Project identifier for multi-scene jobs.

        Returns
        -------
        GenerationResult with status COMPLETED or FAILED.
        Never raises — errors are captured in result.error.
        """
        if job_id is None:
            job_id = str(uuid.uuid4())

        log.info(
            "T2V generate | job=%s | prompt='%.60s' | %dx%d | %.1fs | seed=%d",
            job_id[:8],
            request.prompt,
            request.width,
            request.height,
            request.duration,
            request.seed,
        )

        # 1. Build workflow payload
        try:
            payload = self._wm.build_text_to_video_payload(
                request,
                client_id=job_id,
                workflow_name=request.workflow_name,
            )
        except (FileNotFoundError, ValueError) as exc:
            log.error("T2V workflow error | job=%s | %s", job_id[:8], exc)
            return GenerationResult(
                job_id=job_id,
                scene_id=scene_id,
                project_id=project_id,
                status=GenerationStatus.FAILED,
                mode=GenerationMode.TEXT_TO_VIDEO,
                error=f"Workflow error: {exc}",
            )

        # 2. Submit and wait
        result = self._gm.submit_and_wait(
            workflow_payload=payload,
            job_id=job_id,
            scene_id=scene_id,
            project_id=project_id,
        )
        result.mode = GenerationMode.TEXT_TO_VIDEO

        if result.status != GenerationStatus.COMPLETED:
            return result

        # Stamp scene/project on result before output retrieval
        if scene_id is not None:
            result.scene_id = scene_id
        if project_id is not None:
            result.project_id = project_id

        # 3. Download and validate output
        return self._retrieve_output(result, request)

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _retrieve_output(
        self,
        result: GenerationResult,
        request: GenerationRequest,
    ) -> GenerationResult:
        """Download the generated file and validate it with FFprobe."""
        output_files = getattr(result, "_comfyui_output_files", [])
        if not output_files:
            result.status = GenerationStatus.FAILED
            result.error = "Generation completed but no output files found in ComfyUI history."
            return result

        first = output_files[0]
        try:
            local_path, metadata = self._om.retrieve_and_validate(
                comfyui_filename=first["filename"],
                subfolder=first.get("subfolder", ""),
                job_id=result.job_id,
                scene_id=result.scene_id,
            )
        except Exception as exc:
            result.status = GenerationStatus.FAILED
            result.error = f"Output retrieval failed: {exc}"
            log.error("T2V output retrieval failed | job=%s | %s", result.job_id[:8], exc)
            return result

        result.output_path = str(local_path)
        result.metadata = metadata

        # Log any discrepancies
        discrepancies = self._om.log_discrepancies(
            metadata,
            request.width,
            request.height,
            request.duration,
            request.fps,
        )
        if discrepancies:
            log.warning(
                "T2V output discrepancies | job=%s | %s",
                result.job_id[:8],
                discrepancies,
            )

        log.info(
            "T2V complete | job=%s | output=%s | %.2fs",
            result.job_id[:8],
            Path(local_path).name,
            result.generation_time_seconds or 0,
        )
        return result
