"""
MotionMind AI - FastAPI Backend Integration
Provides REST API endpoints for the generation engine.
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from pathlib import Path
import logging
import uuid
import os

from .engine import GenerationEngine, create_engine, WorkflowType
from .config import VideoConfig, ImageConfig, EngineConfig
from .job import JobStatus, JobResult
from .exceptions import MotionMindError, ConfigurationError, WorkflowError

logger = logging.getLogger(__name__)


def get_env(key: str, default: str) -> str:
    """Get environment variable with default."""
    return os.getenv(key, default)


def get_env_int(key: str, default: int) -> int:
    """Get environment variable as integer with default."""
    try:
        return int(os.getenv(key, str(default)))
    except ValueError:
        return default


# ============================================================
# Pydantic Models (Request/Response Schemas)
# ============================================================

class VideoGenerationRequest(BaseModel):
    """Request model for video generation."""
    prompt: str = Field(..., description="Text prompt describing the video", min_length=1)
    negative_prompt: str = Field(default="", description="Negative prompt")
    duration: float = Field(default=5.0, description="Video duration in seconds", gt=0)
    fps: int = Field(default=24, description="Frames per second", gt=0)
    width: int = Field(default=1280, description="Output width", gt=0)
    height: int = Field(default=704, description="Output height", gt=0)
    steps: int = Field(default=20, description="Sampling steps", gt=0)
    cfg: float = Field(default=5.0, description="CFG scale", gt=0)
    seed: Optional[int] = Field(default=None, description="Random seed")
    sampler_name: str = Field(default="uni_pc", description="Sampler algorithm")
    scheduler: str = Field(default="simple", description="Noise scheduler")
    workflow_type: str = Field(default="text_to_video", description="Workflow type: text_to_video or image_to_video")


class ImageGenerationRequest(BaseModel):
    """Request model for image generation."""
    prompt: str = Field(..., description="Text prompt describing the image", min_length=1)
    negative_prompt: str = Field(default="", description="Negative prompt")
    width: int = Field(default=1024, description="Output width", gt=0)
    height: int = Field(default=1024, description="Output height", gt=0)
    steps: int = Field(default=20, description="Sampling steps", gt=0)
    cfg: float = Field(default=7.0, description="CFG scale", gt=0)
    seed: Optional[int] = Field(default=None, description="Random seed")
    batch_size: int = Field(default=1, description="Number of images", gt=0, le=4)
    sampler_name: str = Field(default="uni_pc", description="Sampler algorithm")
    scheduler: str = Field(default="simple", description="Noise scheduler")


class VideoFromImageRequest(BaseModel):
    """Request model for image-to-video generation."""
    prompt: str = Field(..., description="Text prompt describing the motion", min_length=1)
    image_path: str = Field(..., description="Path to input image")
    negative_prompt: str = Field(default="", description="Negative prompt")
    duration: float = Field(default=5.0, description="Video duration in seconds", gt=0)
    fps: int = Field(default=24, description="Frames per second", gt=0)
    width: int = Field(default=1280, description="Output width", gt=0)
    height: int = Field(default=704, description="Output height", gt=0)
    steps: int = Field(default=20, description="Sampling steps", gt=0)
    cfg: float = Field(default=5.0, description="CFG scale", gt=0)
    seed: Optional[int] = Field(default=None, description="Random seed")
    sampler_name: str = Field(default="uni_pc", description="Sampler algorithm")
    scheduler: str = Field(default="simple", description="Noise scheduler")


class JobResponse(BaseModel):
    """Response model for job creation."""
    job_id: str = Field(..., description="Unique job identifier")
    status: str = Field(..., description="Current job status")
    output_path: Optional[str] = Field(default=None, description="Output file path when completed")
    error: Optional[str] = Field(default=None, description="Error message if failed")
    prompt_id: Optional[str] = Field(default=None, description="ComfyUI prompt ID")
    workflow_type: Optional[str] = Field(default=None, description="Workflow type used")


class JobStatusResponse(BaseModel):
    """Response model for job status."""
    job_id: str
    status: str
    output_paths: List[str] = []
    error: Optional[str] = None
    prompt_id: Optional[str] = None
    workflow_type: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    metadata: Dict[str, Any] = {}


class JobListResponse(BaseModel):
    """Response model for job listing."""
    jobs: List[JobStatusResponse]
    total: int
    stats: Dict[str, int]


class SystemStatusResponse(BaseModel):
    """Response model for system status."""
    connected: bool
    comfyui_url: str
    system_stats: Optional[Dict[str, Any]] = None
    available_workflows: Dict[str, List[str]] = {}
    job_stats: Dict[str, int] = {}


class OutputInfoResponse(BaseModel):
    """Response model for output file info."""
    path: str
    filename: str
    file_type: str
    size_bytes: int
    size_mb: float
    created_at: str
    metadata: Dict[str, Any] = {}


class OutputListResponse(BaseModel):
    """Response model for output listing."""
    outputs: List[OutputInfoResponse]
    total: int
    storage_stats: Dict[str, Any]


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str
    detail: Optional[str] = None


# ============================================================
# FastAPI Application Factory
# ============================================================

def create_app(engine: Optional[GenerationEngine] = None) -> FastAPI:
    """Create and configure FastAPI application."""

    app = FastAPI(
        title="MotionMind AI - Generation API",
        description="REST API for AI video and image generation using Wan 2.2 and ComfyUI",
        version="1.0.0",
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Use provided engine or create default
    if engine is None:
        engine = create_engine()

    # Store engine in app state for access in endpoints
    app.state.engine = engine

    # ============================================================
    # Exception Handlers
    # ============================================================

    @app.exception_handler(MotionMindError)
    async def motionmind_exception_handler(request, exc: MotionMindError):
        return HTTPException(status_code=400, detail=str(exc))

    @app.exception_handler(ConfigurationError)
    async def config_exception_handler(request, exc: ConfigurationError):
        return HTTPException(status_code=422, detail=str(exc))

    @app.exception_handler(WorkflowError)
    async def workflow_exception_handler(request, exc: WorkflowError):
        return HTTPException(status_code=404, detail=str(exc))

    # ============================================================
    # Health & System Endpoints
    # ============================================================

    @app.get("/health", response_model=Dict[str, str])
    async def health_check():
        """Health check endpoint."""
        return {"status": "ok", "service": "motionmind-api"}

    @app.get("/api/v1/status", response_model=SystemStatusResponse)
    async def get_system_status():
        """Get system status and connection info."""
        engine = app.state.engine
        connected = engine.check_connection()
        system_stats = engine.get_system_stats() if connected else None
        workflows = engine.get_available_workflows()
        workflow_info = {
            k.value: [str(p) for p in v] for k, v in workflows.items()
        }

        return SystemStatusResponse(
            connected=connected,
            comfyui_url=engine.config.comfyui_url,
            system_stats=system_stats,
            available_workflows=workflow_info,
            job_stats=engine.get_job_stats(),
        )

    # ============================================================
    # Video Generation Endpoints
    # ============================================================

    @app.post("/api/v1/generate/video", response_model=JobResponse, status_code=202)
    async def generate_video(request: VideoGenerationRequest):
        """Generate video from text prompt."""
        engine = app.state.engine

        try:
            workflow_type = WorkflowType(request.workflow_type)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid workflow_type: {request.workflow_type}. Must be 'text_to_video' or 'image_to_video'"
            )

        job = engine.generate_video(
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            duration=request.duration,
            fps=request.fps,
            width=request.width,
            height=request.height,
            steps=request.steps,
            cfg=request.cfg,
            seed=request.seed,
            sampler_name=request.sampler_name,
            scheduler=request.scheduler,
            workflow_type=workflow_type,
        )

        return JobResponse(
            job_id=job.job_id,
            status=job.status.value,
            output_path=None,
            error=None,
            prompt_id=job.prompt_id,
            workflow_type=job.workflow_type,
        )

    @app.post("/api/v1/generate/video-from-image", response_model=JobResponse, status_code=202)
    async def generate_video_from_image(request: VideoFromImageRequest):
        """Generate video from input image (image-to-video)."""
        engine = app.state.engine

        image_path = Path(request.image_path)
        if not image_path.exists():
            raise HTTPException(status_code=404, detail=f"Input image not found: {request.image_path}")

        job = engine.generate_video_from_image(
            image_path=image_path,
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            duration=request.duration,
            fps=request.fps,
            width=request.width,
            height=request.height,
            steps=request.steps,
            cfg=request.cfg,
            seed=request.seed,
            sampler_name=request.sampler_name,
            scheduler=request.scheduler,
        )

        return JobResponse(
            job_id=job.job_id,
            status=job.status.value,
            output_path=None,
            error=None,
            prompt_id=job.prompt_id,
            workflow_type=job.workflow_type,
        )

    # ============================================================
    # Image Generation Endpoints
    # ============================================================

    @app.post("/api/v1/generate/image", response_model=JobResponse, status_code=202)
    async def generate_image(request: ImageGenerationRequest):
        """Generate image from text prompt."""
        engine = app.state.engine

        job = engine.generate_image(
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            width=request.width,
            height=request.height,
            steps=request.steps,
            cfg=request.cfg,
            seed=request.seed,
            batch_size=request.batch_size,
            sampler_name=request.sampler_name,
            scheduler=request.scheduler,
        )

        return JobResponse(
            job_id=job.job_id,
            status=job.status.value,
            output_path=None,
            error=None,
            prompt_id=job.prompt_id,
            workflow_type=job.workflow_type,
        )

    # ============================================================
    # Job Management Endpoints
    # ============================================================

    @app.get("/api/v1/jobs/{job_id}", response_model=JobStatusResponse)
    async def get_job_status(job_id: str):
        """Get job status and result."""
        engine = app.state.engine
        job = engine.get_job_status(job_id)

        if not job:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

        return JobStatusResponse(
            job_id=job.job_id,
            status=job.status.value,
            output_paths=[str(p) for p in job.output_paths],
            error=job.error,
            prompt_id=job.prompt_id,
            workflow_type=job.workflow_type,
            config=job.config,
            created_at=job.created_at,
            started_at=job.started_at,
            completed_at=job.completed_at,
            metadata=job.metadata,
        )

    @app.get("/api/v1/jobs/{job_id}/result", response_model=JobStatusResponse)
    async def get_job_result(job_id: str):
        """Get final job result (completed jobs only)."""
        engine = app.state.engine
        job = engine.get_job_result(job_id)

        if not job:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

        return JobStatusResponse(
            job_id=job.job_id,
            status=job.status.value,
            output_paths=[str(p) for p in job.output_paths],
            error=job.error,
            prompt_id=job.prompt_id,
            workflow_type=job.workflow_type,
            config=job.config,
            created_at=job.created_at,
            started_at=job.started_at,
            completed_at=job.completed_at,
            metadata=job.metadata,
        )

    @app.post("/api/v1/jobs/{job_id}/cancel", response_model=JobResponse)
    async def cancel_job(job_id: str):
        """Cancel a running job."""
        engine = app.state.engine
        job = engine.get_job_status(job_id)

        if not job:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

        success = engine.cancel_job(job_id)

        updated_job = engine.get_job_status(job_id)

        return JobResponse(
            job_id=updated_job.job_id,
            status=updated_job.status.value,
            output_path=str(updated_job.output_paths[0]) if updated_job.output_paths else None,
            error=updated_job.error,
            prompt_id=updated_job.prompt_id,
            workflow_type=updated_job.workflow_type,
        )

    @app.get("/api/v1/jobs", response_model=JobListResponse)
    async def list_jobs(
        status: Optional[str] = Query(None, description="Filter by status"),
        limit: int = Query(100, ge=1, le=1000, description="Max results"),
    ):
        """List jobs with optional filtering."""
        engine = app.state.engine

        status_filter = None
        if status:
            try:
                status_filter = JobStatus(status)
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid status: {status}")

        jobs = engine.list_jobs(status=status_filter, limit=limit)

        return JobListResponse(
            jobs=[
                JobStatusResponse(
                    job_id=j.job_id,
                    status=j.status.value,
                    output_paths=[str(p) for p in j.output_paths],
                    error=j.error,
                    prompt_id=j.prompt_id,
                    workflow_type=j.workflow_type,
                    config=j.config,
                    created_at=j.created_at,
                    started_at=j.started_at,
                    completed_at=j.completed_at,
                    metadata=j.metadata,
                )
                for j in jobs
            ],
            total=len(jobs),
            stats=engine.get_job_stats(),
        )

    # ============================================================
    # Output Management Endpoints
    # ============================================================

    @app.get("/api/v1/outputs", response_model=OutputListResponse)
    async def list_outputs(
        file_type: Optional[str] = Query(None, description="Filter by type: video, image, gif"),
        job_id: Optional[str] = Query(None, description="Filter by job ID"),
        limit: int = Query(100, ge=1, le=1000, description="Max results"),
    ):
        """List generated outputs."""
        engine = app.state.engine
        outputs = engine.list_outputs(file_type=file_type, job_id=job_id, limit=limit)
        storage_stats = engine.get_storage_stats()

        return OutputListResponse(
            outputs=[
                OutputInfoResponse(
                    path=str(o.path),
                    filename=o.filename,
                    file_type=o.file_type,
                    size_bytes=o.size_bytes,
                    size_mb=round(o.size_bytes / (1024 * 1024), 2),
                    created_at=o.created_at.isoformat(),
                    metadata=o.metadata,
                )
                for o in outputs
            ],
            total=len(outputs),
            storage_stats=storage_stats,
        )

    @app.get("/api/v1/outputs/{output_path:path}", response_model=OutputInfoResponse)
    async def get_output_info(output_path: str):
        """Get detailed info for a specific output file."""
        engine = app.state.engine
        path = Path(output_path)

        # Security: ensure path is within outputs directory
        try:
            path.resolve().relative_to(engine.config.outputs_dir.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        info = engine.get_output_info(path)
        if not info:
            raise HTTPException(status_code=404, detail=f"Output not found: {output_path}")

        return OutputInfoResponse(
            path=str(info.path),
            filename=info.filename,
            file_type=info.file_type,
            size_bytes=info.size_bytes,
            size_mb=round(info.size_bytes / (1024 * 1024), 2),
            created_at=info.created_at.isoformat(),
            metadata=info.metadata,
        )

    # ============================================================
    # Workflow Information Endpoints
    # ============================================================

    @app.get("/api/v1/workflows", response_model=Dict[str, List[str]])
    async def list_workflows():
        """List available workflow files by type."""
        engine = app.state.engine
        workflows = engine.get_available_workflows()
        return {k.value: [str(p) for p in v] for k, v in workflows.items()}

    @app.get("/api/v1/workflows/{workflow_type}/requirements")
    async def get_workflow_requirements(workflow_type: str):
        """Get model and node requirements for a workflow type."""
        engine = app.state.engine
        try:
            wf_type = WorkflowType(workflow_type)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid workflow type: {workflow_type}")

        return engine.get_workflow_requirements(wf_type)

    @app.get("/api/v1/workflows/{workflow_type}/validate")
    async def validate_workflow(workflow_type: str):
        """Validate a workflow type can be loaded."""
        engine = app.state.engine
        try:
            wf_type = WorkflowType(workflow_type)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid workflow type: {workflow_type}")

        valid = engine.validate_workflow(wf_type)
        return {"workflow_type": workflow_type, "valid": valid}

    return app


# ============================================================
# Standalone Application Entry Point
# ============================================================

def main():
    """Run the API server."""
    import uvicorn

    engine = create_engine()
    app = create_app(engine)

    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8002"))
    log_level = os.getenv("LOG_LEVEL", "info")

    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level=log_level,
    )


if __name__ == "__main__":
    main()