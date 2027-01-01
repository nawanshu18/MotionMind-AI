"""
MotionMind AI - Generation Engine
Main orchestration class for video and image generation.
"""
import threading
import time
from pathlib import Path
from typing import Optional, Dict, Any, List, Callable
import logging

from .config import (
    EngineConfig,
    VideoConfig,
    ImageConfig,
    GenerationConfig,
    DEFAULT_VIDEO_CONFIG,
    DEFAULT_IMAGE_CONFIG,
)
from .workflow import WorkflowManager, WorkflowType, WORKFLOW_REQUIREMENTS
from .client import ComfyUIClient
from .job import JobManager, JobStatus, JobResult
from .output import OutputManager, OutputInfo
from .exceptions import (
    MotionMindError,
    ConfigurationError,
    WorkflowError,
    ConnectionError,
    GenerationError,
    TimeoutError,
    OutputError,
    ModelNotFoundError,
)

logger = logging.getLogger(__name__)

# Load .env file if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class GenerationEngine:
    """
    Main generation engine orchestrating all components.

    Provides high-level API for:
    - Text-to-video generation
    - Image-to-video generation
    - Text-to-image generation
    - Job management and monitoring
    """

    def __init__(self, config: Optional[EngineConfig] = None):
        self.config = config or EngineConfig()

        # Initialize components
        self.client = ComfyUIClient(
            server_url=self.config.comfyui_url,
            timeout=60,
            max_retries=self.config.max_retries,
        )
        self.workflow_manager = None  # Will be set per workflow type
        self.job_manager = JobManager()
        self.output_manager = OutputManager(
            base_output_dir=self.config.outputs_dir,
            organize_by_date=True,
            organize_by_type=True,
        )

        # Track available workflows
        self._available_workflows: Dict[WorkflowType, List[Path]] = {}
        self._refresh_workflows()

        # Background worker for job polling
        self._worker_thread: Optional[threading.Thread] = None
        self._worker_running = False

        logger.info("GenerationEngine initialized")

    def _refresh_workflows(self):
        """Discover available workflow files."""
        self._available_workflows = WorkflowManager.list_available_workflows(
            self.config.workflows_dir
        )
        for wf_type, files in self._available_workflows.items():
            logger.info(f"Found {len(files)} workflow(s) for {wf_type.value}")

    def _get_workflow_manager(self, workflow_type: WorkflowType) -> WorkflowManager:
        """Get or create workflow manager for type."""
        if self.workflow_manager and self.workflow_manager.workflow_type == workflow_type:
            return self.workflow_manager

        try:
            self.workflow_manager = WorkflowManager.create_for_type(
                workflow_type, self.config.workflows_dir
            )
            return self.workflow_manager
        except WorkflowError as e:
            logger.error(f"Failed to load {workflow_type.value} workflow: {e}")
            raise

    def check_connection(self) -> bool:
        """Check ComfyUI connection."""
        return self.client.is_connected()

    def get_system_stats(self) -> Optional[Dict[str, Any]]:
        """Get ComfyUI system statistics."""
        return self.client.get_system_stats()

    # ============================================================
    # VIDEO GENERATION
    # ============================================================

    def generate_video(
        self,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        fps: int = 24,
        width: int = 1280,
        height: int = 704,
        steps: int = 20,
        cfg: float = 5.0,
        seed: Optional[int] = None,
        sampler_name: str = "uni_pc",
        scheduler: str = "simple",
        workflow_type: WorkflowType = WorkflowType.TEXT_TO_VIDEO,
        callback: Optional[Callable[[JobResult], None]] = None,
    ) -> JobResult:
        """
        Generate video from text prompt.

        Args:
            prompt: Text description of desired video
            negative_prompt: Things to avoid in generation
            duration: Video duration in seconds
            fps: Frames per second
            width: Output width
            height: Output height
            steps: Sampling steps
            cfg: Classifier-free guidance scale
            seed: Random seed (None for random)
            sampler_name: Sampler algorithm
            scheduler: Noise scheduler
            workflow_type: TEXT_TO_VIDEO or IMAGE_TO_VIDEO
            callback: Optional callback for job status updates

        Returns:
            JobResult with job_id and initial status
        """
        # Validate workflow type
        if workflow_type not in (WorkflowType.TEXT_TO_VIDEO, WorkflowType.IMAGE_TO_VIDEO):
            raise ConfigurationError(f"Invalid workflow type for video: {workflow_type}")

        # Create config
        config = VideoConfig(
            prompt=prompt,
            negative_prompt=negative_prompt,
            duration=duration,
            fps=fps,
            width=width,
            height=height,
            steps=steps,
            cfg=cfg,
            seed=seed,
            sampler_name=sampler_name,
            scheduler=scheduler,
        )

        # Create job
        job = self.job_manager.create_job(
            workflow_type=workflow_type.value,
            config=config.to_dict(),
        )

        if callback:
            self.job_manager.register_callback(job.job_id, callback)

        # Start generation in background
        thread = threading.Thread(
            target=self._run_video_generation,
            args=(job.job_id, config, workflow_type),
            daemon=True,
        )
        thread.start()

        return job

    def _run_video_generation(
        self,
        job_id: str,
        config: VideoConfig,
        workflow_type: WorkflowType,
    ):
        """Background video generation task."""
        try:
            self.job_manager.update_job_status(job_id, JobStatus.RUNNING)

            # Get workflow manager
            wf_manager = self._get_workflow_manager(workflow_type)

            # Apply config
            wf_manager.apply_video_config(config)

            # Save configured workflow
            workflow_path = self.config.outputs_dir / f"job_{job_id}_workflow.json"
            wf_manager.save(workflow_path)

            # Submit to ComfyUI
            prompt_id = self.client.queue_prompt(wf_manager.get_workflow())
            self.job_manager.set_prompt_id(job_id, prompt_id)

            # Wait for completion
            job_data = self.client.wait_for_completion(
                prompt_id,
                interval=self.config.poll_interval,
                timeout=self.config.default_timeout,
            )

            # Download outputs
            downloaded = self.client.download_outputs(
                job_data,
                output_folder=self.config.outputs_dir,
            )

            # Organize outputs
            output_infos = self.output_manager.save_outputs(
                [Path(p) for p in downloaded],
                file_type="video",
                job_id=job_id,
                metadata={"config": config.to_dict(), "prompt_id": prompt_id},
            )

            # Update job with success
            self.job_manager.update_job_status(
                job_id,
                JobStatus.COMPLETED,
                output_paths=[info.path for info in output_infos],
            )

        except TimeoutError as e:
            logger.error(f"[JOB] {job_id} timed out: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.TIMEOUT, error=str(e))

        except GenerationError as e:
            logger.error(f"[JOB] {job_id} generation failed: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

        except ConnectionError as e:
            logger.error(f"[JOB] {job_id} connection failed: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

        except Exception as e:
            logger.exception(f"[JOB] {job_id} unexpected error: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

    def generate_video_from_image(
        self,
        image_path: Path,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        fps: int = 24,
        width: int = 1280,
        height: int = 704,
        steps: int = 20,
        cfg: float = 5.0,
        seed: Optional[int] = None,
        sampler_name: str = "uni_pc",
        scheduler: str = "simple",
        callback: Optional[Callable[[JobResult], None]] = None,
    ) -> JobResult:
        """
        Generate video from an input image (image-to-video).

        Args:
            image_path: Path to input image
            prompt: Text description of desired motion/video
            negative_prompt: Things to avoid
            duration: Video duration in seconds
            fps: Frames per second
            width: Output width
            height: Output height
            steps: Sampling steps
            cfg: Classifier-free guidance scale
            seed: Random seed
            sampler_name: Sampler algorithm
            scheduler: Noise scheduler
            callback: Optional callback for job status updates

        Returns:
            JobResult with job_id and initial status
        """
        if not image_path.exists():
            raise FileNotFoundError(f"Input image not found: {image_path}")

        # Upload image to ComfyUI first
        upload_result = self.client.upload_image(image_path)
        uploaded_filename = upload_result.get("name", image_path.name)

        # Create config
        config = VideoConfig(
            prompt=prompt,
            negative_prompt=negative_prompt,
            duration=duration,
            fps=fps,
            width=width,
            height=height,
            steps=steps,
            cfg=cfg,
            seed=seed,
            sampler_name=sampler_name,
            scheduler=scheduler,
        )

        # Add image reference to config metadata
        config_dict = config.to_dict()
        config_dict["input_image"] = uploaded_filename

        # Create job
        job = self.job_manager.create_job(
            workflow_type=WorkflowType.IMAGE_TO_VIDEO.value,
            config=config_dict,
        )

        if callback:
            self.job_manager.register_callback(job.job_id, callback)

        # Start generation in background
        thread = threading.Thread(
            target=self._run_image_to_video_generation,
            args=(job.job_id, config, uploaded_filename),
            daemon=True,
        )
        thread.start()

        return job

    def _run_image_to_video_generation(
        self,
        job_id: str,
        config: VideoConfig,
        input_image: str,
    ):
        """Background image-to-video generation task."""
        try:
            self.job_manager.update_job_status(job_id, JobStatus.RUNNING)

            # Get image-to-video workflow
            wf_manager = self._get_workflow_manager(WorkflowType.IMAGE_TO_VIDEO)

            # Apply config
            wf_manager.apply_video_config(config)

            # Update workflow to use uploaded image
            # Connect the uploaded image to the LoadImage node (node 60)
            workflow = wf_manager.get_workflow()
            if "60" in workflow:
                workflow["60"]["inputs"]["image"] = input_image
                logger.info(f"Connected input image {input_image} to LoadImage node")
            else:
                logger.warning("LoadImage node (60) not found in workflow - image may not be used")

            # Save configured workflow
            workflow_path = self.config.outputs_dir / f"job_{job_id}_workflow.json"
            wf_manager.save(workflow_path)

            # Submit to ComfyUI
            prompt_id = self.client.queue_prompt(workflow)
            self.job_manager.set_prompt_id(job_id, prompt_id)

            # Wait for completion
            job_data = self.client.wait_for_completion(
                prompt_id,
                interval=self.config.poll_interval,
                timeout=self.config.default_timeout,
            )

            # Download outputs
            downloaded = self.client.download_outputs(
                job_data,
                output_folder=self.config.outputs_dir,
            )

            # Organize outputs
            output_infos = self.output_manager.save_outputs(
                [Path(p) for p in downloaded],
                file_type="video",
                job_id=job_id,
                metadata={"config": config.to_dict(), "prompt_id": prompt_id, "input_image": input_image},
            )

            # Update job with success
            self.job_manager.update_job_status(
                job_id,
                JobStatus.COMPLETED,
                output_paths=[info.path for info in output_infos],
            )

        except TimeoutError as e:
            logger.error(f"[JOB] {job_id} timed out: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.TIMEOUT, error=str(e))

        except GenerationError as e:
            logger.error(f"[JOB] {job_id} generation failed: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

        except ConnectionError as e:
            logger.error(f"[JOB] {job_id} connection failed: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

        except Exception as e:
            logger.exception(f"[JOB] {job_id} unexpected error: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

    # ============================================================
    # IMAGE GENERATION
    # ============================================================

    def generate_image(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 1024,
        height: int = 1024,
        steps: int = 20,
        cfg: float = 7.0,
        seed: Optional[int] = None,
        batch_size: int = 1,
        sampler_name: str = "uni_pc",
        scheduler: str = "simple",
        callback: Optional[Callable[[JobResult], None]] = None,
    ) -> JobResult:
        """
        Generate image from text prompt.

        Args:
            prompt: Text description of desired image
            negative_prompt: Things to avoid
            width: Output width
            height: Output height
            steps: Sampling steps
            cfg: Classifier-free guidance scale
            seed: Random seed
            batch_size: Number of images to generate
            sampler_name: Sampler algorithm
            scheduler: Noise scheduler
            callback: Optional callback for job status updates

        Returns:
            JobResult with job_id and initial status
        """
        config = ImageConfig(
            prompt=prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            steps=steps,
            cfg=cfg,
            seed=seed,
            batch_size=batch_size,
            sampler_name=sampler_name,
            scheduler=scheduler,
        )

        job = self.job_manager.create_job(
            workflow_type=WorkflowType.TEXT_TO_IMAGE.value,
            config=config.to_dict(),
        )

        if callback:
            self.job_manager.register_callback(job.job_id, callback)

        thread = threading.Thread(
            target=self._run_image_generation,
            args=(job.job_id, config),
            daemon=True,
        )
        thread.start()

        return job

    def _run_image_generation(
        self,
        job_id: str,
        config: ImageConfig,
    ):
        """Background image generation task."""
        try:
            self.job_manager.update_job_status(job_id, JobStatus.RUNNING)

            wf_manager = self._get_workflow_manager(WorkflowType.TEXT_TO_IMAGE)
            wf_manager.apply_image_config(config)

            workflow_path = self.config.outputs_dir / f"job_{job_id}_workflow.json"
            wf_manager.save(workflow_path)

            prompt_id = self.client.queue_prompt(wf_manager.get_workflow())
            self.job_manager.set_prompt_id(job_id, prompt_id)

            job_data = self.client.wait_for_completion(
                prompt_id,
                interval=self.config.poll_interval,
                timeout=self.config.default_timeout,
            )

            downloaded = self.client.download_outputs(
                job_data,
                output_folder=self.config.outputs_dir,
            )

            output_infos = self.output_manager.save_outputs(
                [Path(p) for p in downloaded],
                file_type="image",
                job_id=job_id,
                metadata={"config": config.to_dict(), "prompt_id": prompt_id},
            )

            self.job_manager.update_job_status(
                job_id,
                JobStatus.COMPLETED,
                output_paths=[info.path for info in output_infos],
            )

        except TimeoutError as e:
            logger.error(f"[JOB] {job_id} timed out: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.TIMEOUT, error=str(e))

        except GenerationError as e:
            logger.error(f"[JOB] {job_id} generation failed: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

        except ConnectionError as e:
            logger.error(f"[JOB] {job_id} connection failed: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

        except Exception as e:
            logger.exception(f"[JOB] {job_id} unexpected error: {e}")
            self.job_manager.update_job_status(job_id, JobStatus.FAILED, error=str(e))

    # ============================================================
    # JOB MANAGEMENT
    # ============================================================

    def get_job_status(self, job_id: str) -> Optional[JobResult]:
        """Get current status of a job."""
        return self.job_manager.get_job(job_id)

    def get_job_result(self, job_id: str) -> Optional[JobResult]:
        """Get final result of a completed job."""
        job = self.job_manager.get_job(job_id)
        if job and job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.TIMEOUT):
            return job
        return job  # Return anyway for status checking

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a running job."""
        job = self.job_manager.get_job(job_id)
        if not job:
            return False

        if job.prompt_id:
            success = self.client.cancel_job(job.prompt_id)
            if success:
                self.job_manager.update_job_status(job_id, JobStatus.CANCELLED)
            return success

        # If not yet submitted, just mark as cancelled
        self.job_manager.update_job_status(job_id, JobStatus.CANCELLED)
        return True

    def list_jobs(
        self,
        status: Optional[JobStatus] = None,
        limit: int = 100,
    ) -> List[JobResult]:
        """List jobs with optional filtering."""
        return self.job_manager.list_jobs(status, limit)

    def get_job_stats(self) -> Dict[str, int]:
        """Get job statistics."""
        return self.job_manager.get_stats()

    # ============================================================
    # OUTPUT MANAGEMENT
    # ============================================================

    def list_outputs(
        self,
        file_type: Optional[str] = None,
        job_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[OutputInfo]:
        """List generated outputs."""
        return self.output_manager.list_outputs(file_type, job_id, limit)

    def get_output_info(self, path: Path) -> Optional[OutputInfo]:
        """Get detailed info for an output file."""
        return self.output_manager.get_output_info(path)

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        return self.output_manager.get_storage_stats()

    # ============================================================
    # WORKFLOW INFO
    # ============================================================

    def get_available_workflows(self) -> Dict[WorkflowType, List[Path]]:
        """Get available workflow files by type."""
        return self._available_workflows

    def get_workflow_requirements(self, workflow_type: WorkflowType) -> Dict[str, Any]:
        """Get model and node requirements for a workflow type."""
        return WORKFLOW_REQUIREMENTS.get(workflow_type, {})

    def validate_workflow(self, workflow_type: WorkflowType) -> bool:
        """Validate a workflow type can be loaded."""
        try:
            self._get_workflow_manager(workflow_type)
            return True
        except WorkflowError:
            return False


# Convenience function for simple usage
def create_engine(
    comfyui_url: str = "http://127.0.0.1:8188",
    workflows_dir: str = "workflows",
    outputs_dir: str = "outputs",
) -> GenerationEngine:
    """Create a GenerationEngine with default configuration."""
    config = EngineConfig(
        comfyui_url=comfyui_url,
        workflows_dir=Path(workflows_dir),
        outputs_dir=Path(outputs_dir),
    )
    return GenerationEngine(config)