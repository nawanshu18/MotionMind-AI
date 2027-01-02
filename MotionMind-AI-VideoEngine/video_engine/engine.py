"""
video_engine/engine.py
======================

VideoEngine — main entry point for the AI Video and Image Generation module.

Phase 7: All sub-components wired. generate_video(), generate_video_from_image(),
and generate_multiple_scenes() are fully implemented. Real generation requires
ComfyUI running with the correct model loaded.

Architecture
------------
  VideoEngine
    ├── WorkflowManager   — builds parameterised ComfyUI payloads
    ├── GenerationManager — submits, polls, retries
    ├── OutputManager     — downloads, validates with FFprobe
    └── ComfyUIClient     — all HTTP communication
"""

from __future__ import annotations

import uuid
from typing import Optional, Union

from video_engine.config import settings
from video_engine.logger import get_logger
from video_engine.model_config import get_active_model
from video_engine.models import (
    GenerationMode,
    GenerationRequest,
    GenerationResult,
    GenerationStatus,
    ImageToVideoRequest,
    MultiSceneResult,
    ProjectScenes,
    SceneInput,
)

log = get_logger(__name__)


class VideoEngine:
    """
    AI Video and Image Generation Engine.

    Public interface for the MotionMind AI generation module.
    Nawanshu's backend imports and calls this class directly.

    Does NOT:
      - Enhance or process prompts          (Mukta)
      - Merge clips or add audio            (Jayesh)
      - Expose HTTP endpoints               (Nawanshu)
      - Render any UI                       (Tanuja)

    Usage
    -----
        engine = VideoEngine()
        result = engine.generate_video(
            prompt="Aerial mountain landscape at sunrise",
            duration=5, width=832, height=480,
        )
        if result.is_successful():
            print(result.output_path)
            print(result.metadata.duration)
    """

    def __init__(self) -> None:
        log.info("Initialising VideoEngine")
        settings.ensure_directories()
        self._model = get_active_model()
        self._init_components()
        log.info(
            "VideoEngine ready | model=%s | ComfyUI=%s | output=%s",
            self._model.name,
            settings.comfyui_base_url,
            settings.output_dir,
        )

    def _init_components(self) -> None:
        """Lazily import and initialise sub-components to avoid circular imports."""
        from comfyui.client import ComfyUIClient
        from video_engine.workflow_manager import WorkflowManager
        from video_engine.generation_manager import GenerationManager
        from video_engine.output_manager import OutputManager

        self._comfyui_client = ComfyUIClient(
            base_url=settings.comfyui_base_url,
            timeout=30,
        )
        self._workflow_manager = WorkflowManager()
        self._generation_manager = GenerationManager(self._comfyui_client)
        self._output_manager = OutputManager(self._comfyui_client)

    # ------------------------------------------------------------------
    # Text-to-Video
    # ------------------------------------------------------------------

    def generate_video(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        duration: float = 5.0,
        width: int = 832,
        height: int = 480,
        fps: int = 16,
        seed: int = -1,
        workflow_name: Optional[str] = None,
    ) -> GenerationResult:
        """
        Generate a video clip from a text prompt.

        Parameters
        ----------
        prompt:           Scene description (prepared by Mukta's module).
        negative_prompt:  Elements to suppress.
        duration:         Target duration in seconds (1–30).
        width:            Output width in pixels (divisible by 8).
        height:           Output height in pixels (divisible by 8).
        fps:              Frames per second.
        seed:             Random seed; -1 = random each run.
        workflow_name:    Override workflow JSON name. None = model default.

        Returns
        -------
        GenerationResult with status, output_path, and verified metadata.
        """
        job_id = str(uuid.uuid4())
        log.info(
            "T2V | job=%s | prompt='%.50s' | %dx%d | %.1fs",
            job_id[:8], prompt, width, height, duration,
        )

        # 1. Validate input
        request = GenerationRequest(
            prompt=prompt,
            negative_prompt=negative_prompt,
            duration=duration,
            width=width,
            height=height,
            fps=fps,
            seed=seed,
            workflow_name=workflow_name,
        )

        # 2. Dry-run mode: return a mock completed result
        if settings.dry_run:
            return self._dry_run_result(job_id, GenerationMode.TEXT_TO_VIDEO)

        # 3. Build ComfyUI payload
        try:
            payload = self._workflow_manager.build_text_to_video_payload(
                request, client_id=job_id, workflow_name=workflow_name
            )
        except (FileNotFoundError, ValueError) as exc:
            return self._failed_result(job_id, f"Workflow error: {exc}")

        # 4. Submit and wait
        result = self._generation_manager.submit_and_wait(
            payload, job_id=job_id
        )
        result.mode = GenerationMode.TEXT_TO_VIDEO

        if result.status != GenerationStatus.COMPLETED:
            return result

        # 5. Download and validate output
        return self._retrieve_and_validate(result, request.width, request.height,
                                           request.duration, request.fps)

    # ------------------------------------------------------------------
    # Image-to-Video
    # ------------------------------------------------------------------

    def generate_video_from_image(
        self,
        image_path: str,
        motion_prompt: str,
        negative_prompt: Optional[str] = None,
        duration: float = 5.0,
        seed: int = -1,
        workflow_name: Optional[str] = None,
    ) -> GenerationResult:
        """
        Generate a video clip from a still image and a motion prompt.

        Parameters
        ----------
        image_path:     Path to input image (.png, .jpg, .webp).
        motion_prompt:  Prepared motion description (from Mukta's module).
        negative_prompt: Elements to suppress.
        duration:       Target duration in seconds.
        seed:           Random seed; -1 = random.
        workflow_name:  Override workflow JSON name.

        Returns
        -------
        GenerationResult with status, output_path, and verified metadata.
        """
        job_id = str(uuid.uuid4())
        log.info(
            "I2V | job=%s | image=%s | prompt='%.50s'",
            job_id[:8], image_path, motion_prompt,
        )

        # 1. Validate input (also checks image file exists)
        request = ImageToVideoRequest(
            image_path=image_path,
            motion_prompt=motion_prompt,
            negative_prompt=negative_prompt,
            duration=duration,
            seed=seed,
            workflow_name=workflow_name,
        )

        if settings.dry_run:
            return self._dry_run_result(job_id, GenerationMode.IMAGE_TO_VIDEO)

        # 2. Upload image to ComfyUI
        try:
            from pathlib import Path
            stored_name = self._comfyui_client.upload_image(Path(request.image_path))
        except (FileNotFoundError, ConnectionError, RuntimeError) as exc:
            return self._failed_result(job_id, f"Image upload failed: {exc}")

        # 3. Build payload
        try:
            payload = self._workflow_manager.build_image_to_video_payload(
                request,
                uploaded_image_name=stored_name,
                client_id=job_id,
                workflow_name=workflow_name,
            )
        except (FileNotFoundError, ValueError) as exc:
            return self._failed_result(job_id, f"Workflow error: {exc}")

        # 4. Submit and wait
        result = self._generation_manager.submit_and_wait(
            payload, job_id=job_id
        )
        result.mode = GenerationMode.IMAGE_TO_VIDEO

        if result.status != GenerationStatus.COMPLETED:
            return result

        # 5. Download and validate
        return self._retrieve_and_validate(
            result, self._model.max_width, self._model.max_height,
            request.duration, 16,
        )

    # ------------------------------------------------------------------
    # Multi-Scene Generation
    # ------------------------------------------------------------------

    def generate_multiple_scenes(
        self,
        project_data: Union[ProjectScenes, dict],
    ) -> MultiSceneResult:
        """
        Generate individual video clips for each scene in a project.

        Scenes are processed sequentially. Each scene receives its own
        GenerationResult with its own output file. Clips are NOT merged —
        merging is Jayesh's responsibility.

        Parameters
        ----------
        project_data:
            ProjectScenes instance or a raw dict matching that schema.
            Produced by Mukta's module.

        Returns
        -------
        MultiSceneResult containing one GenerationResult per scene.
        """
        if isinstance(project_data, dict):
            project_data = ProjectScenes(**project_data)

        log.info(
            "Multi-scene | project=%s | scenes=%d",
            project_data.project_id,
            len(project_data.scenes),
        )

        multi = MultiSceneResult(
            project_id=project_data.project_id,
            total_scenes=len(project_data.scenes),
        )

        for scene in project_data.scenes:
            result = self._generate_single_scene(scene, project_data)
            multi.results.append(result)

            if result.is_successful():
                multi.completed_scenes += 1
                log.info(
                    "Scene %d/%d done | output=%s",
                    scene.scene_id,
                    project_data.scenes[-1].scene_id,
                    result.output_path,
                )
            else:
                multi.failed_scenes += 1
                log.warning(
                    "Scene %d failed | error=%s",
                    scene.scene_id,
                    result.error,
                )

        log.info(
            "Multi-scene complete | project=%s | ok=%d | failed=%d",
            project_data.project_id,
            multi.completed_scenes,
            multi.failed_scenes,
        )
        return multi

    def _generate_single_scene(
        self,
        scene: SceneInput,
        project: ProjectScenes,
    ) -> GenerationResult:
        """
        Generate one scene — routes to T2V or I2V based on scene.image_path.
        """
        if scene.image_path:
            result = self.generate_video_from_image(
                image_path=scene.image_path,
                motion_prompt=scene.prompt,
                negative_prompt=scene.negative_prompt,
                duration=scene.duration,
                seed=scene.seed,
            )
        else:
            result = self.generate_video(
                prompt=scene.prompt,
                negative_prompt=scene.negative_prompt,
                duration=scene.duration,
                width=scene.width or project.default_width,
                height=scene.height or project.default_height,
                fps=scene.fps or project.default_fps,
                seed=scene.seed,
            )

        result.scene_id = scene.scene_id
        result.project_id = project.project_id
        return result

    # ------------------------------------------------------------------
    # Status and health
    # ------------------------------------------------------------------

    def check_comfyui_connection(self) -> bool:
        """
        Return True if ComfyUI is reachable at the configured address.
        Safe to call at any time — never raises.
        """
        ok = self._comfyui_client.check_connection()
        log.info("ComfyUI connection: %s", "OK" if ok else "UNREACHABLE")
        return ok

    def get_engine_status(self) -> dict:
        """
        Return current engine status and dependency state.
        """
        comfyui_ok = False
        try:
            comfyui_ok = self._comfyui_client.check_connection()
        except Exception:
            pass

        return {
            "engine_version": "1.0.0",
            "phase": 12,
            "active_model": self._model.name,
            "active_model_licence": self._model.licence,
            "comfyui_url": settings.comfyui_base_url,
            "comfyui_reachable": comfyui_ok,
            "output_dir": str(settings.output_dir),
            "output_dir_exists": settings.output_dir.exists(),
            "input_dir": str(settings.input_dir),
            "input_dir_exists": settings.input_dir.exists(),
            "dry_run": settings.dry_run,
            "workflows_available": self._workflow_manager.list_available_workflows(),
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _retrieve_and_validate(
        self,
        result: GenerationResult,
        req_width: int,
        req_height: int,
        req_duration: float,
        req_fps: int,
    ) -> GenerationResult:
        """
        Download the generated file from ComfyUI, validate it with FFprobe,
        and populate result.output_path and result.metadata.
        """
        output_files = getattr(result, "_comfyui_output_files", [])
        if not output_files:
            result.status = GenerationStatus.FAILED
            result.error = "No output files attached to result."
            return result

        first_file = output_files[0]
        try:
            local_path, metadata = self._output_manager.retrieve_and_validate(
                comfyui_filename=first_file["filename"],
                subfolder=first_file.get("subfolder", ""),
                job_id=result.job_id,
                scene_id=result.scene_id,
            )
        except (ConnectionError, RuntimeError, FileNotFoundError) as exc:
            result.status = GenerationStatus.FAILED
            result.error = f"Output retrieval/validation failed: {exc}"
            log.error(result.error)
            return result

        result.output_path = str(local_path)
        result.metadata = metadata

        # Log any discrepancies between request and actual output
        discrepancies = self._output_manager.log_discrepancies(
            metadata, req_width, req_height, req_duration, req_fps
        )
        if discrepancies:
            log.warning("Output discrepancies for job %s: %s", result.job_id[:8], discrepancies)

        return result

    @staticmethod
    def _dry_run_result(job_id: str, mode: GenerationMode) -> GenerationResult:
        """
        Return a SIMULATED result for dry-run mode.

        This result does NOT represent a real generated video.
        The output_path points to a file that does not exist.
        The metadata contains hardcoded placeholder values, not FFprobe measurements.
        Use DRY_RUN=true only to test pipeline logic, not generation quality.
        """
        from video_engine.models import VideoMetadata
        log.info("DRY_RUN mode: returning SIMULATED (non-real) result for job %s", job_id[:8])
        return GenerationResult(
            job_id=job_id,
            status=GenerationStatus.COMPLETED,
            mode=mode,
            output_path=f"outputs/dry_run_{job_id[:8]}.mp4",  # file does not exist
            metadata=VideoMetadata(
                duration=5.0,   # simulated — not measured by FFprobe
                width=832,      # simulated
                height=480,     # simulated
                fps=16.0,       # simulated
                codec="h264",   # simulated
                file_size=0,    # 0 = no real file
            ),
            generation_time_seconds=0.0,
            error=None,
        )

    @staticmethod
    def _failed_result(job_id: str, error: str) -> GenerationResult:
        """Return a FAILED result with the given error message."""
        return GenerationResult(
            job_id=job_id,
            status=GenerationStatus.FAILED,
            error=error,
        )

    def __del__(self) -> None:
        """Clean up the HTTP client on garbage collection."""
        try:
            if hasattr(self, "_comfyui_client") and self._comfyui_client:
                self._comfyui_client.close()
        except Exception:
            pass
