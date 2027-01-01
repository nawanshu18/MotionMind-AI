"""
MotionMind AI - Job Management
"""
import uuid
import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from pathlib import Path
import logging
import threading

logger = logging.getLogger(__name__)


class JobStatus(Enum):
    """Job status enumeration."""
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


@dataclass
class JobResult:
    """Result of a completed job."""
    job_id: str
    status: JobStatus
    output_paths: List[Path] = field(default_factory=list)
    error: Optional[str] = None
    prompt_id: Optional[str] = None
    workflow_type: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses."""
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "output_paths": [str(p) for p in self.output_paths],
            "error": self.error,
            "prompt_id": self.prompt_id,
            "workflow_type": self.workflow_type,
            "config": self.config,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "metadata": self.metadata,
        }


class JobManager:
    """Manages generation jobs with thread-safe operations."""

    def __init__(self):
        self._jobs: Dict[str, JobResult] = {}
        self._lock = threading.RLock()
        self._callbacks: Dict[str, List[callable]] = {}

    def create_job(
        self,
        workflow_type: str,
        config: Dict[str, Any],
        prompt_id: Optional[str] = None,
    ) -> JobResult:
        """Create a new job entry."""
        job_id = str(uuid.uuid4())[:8]  # Short unique ID

        with self._lock:
            job = JobResult(
                job_id=job_id,
                status=JobStatus.PENDING,
                workflow_type=workflow_type,
                config=config,
                prompt_id=prompt_id,
            )
            self._jobs[job_id] = job
            logger.info(f"[JOB] Created: {job_id} ({workflow_type})")
            return job

    def get_job(self, job_id: str) -> Optional[JobResult]:
        """Get job by ID."""
        with self._lock:
            return self._jobs.get(job_id)

    def update_job_status(
        self,
        job_id: str,
        status: JobStatus,
        error: Optional[str] = None,
        output_paths: Optional[List[Path]] = None,
        prompt_id: Optional[str] = None,
    ) -> Optional[JobResult]:
        """Update job status."""
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                logger.warning(f"[JOB] Not found: {job_id}")
                return None

            old_status = job.status
            job.status = status

            if error:
                job.error = error

            if output_paths:
                job.output_paths = output_paths

            if prompt_id:
                job.prompt_id = prompt_id

            # Track timestamps
            if status == JobStatus.QUEUED and old_status == JobStatus.PENDING:
                job.started_at = time.time()
            elif status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.TIMEOUT):
                job.completed_at = time.time()

            logger.info(f"[JOB] {job_id}: {old_status.value} -> {status.value}")

            # Trigger callbacks
            self._trigger_callbacks(job_id, job)

            return job

    def set_prompt_id(self, job_id: str, prompt_id: str) -> Optional[JobResult]:
        """Set ComfyUI prompt ID for a job."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.prompt_id = prompt_id
                job.status = JobStatus.QUEUED
                job.started_at = time.time()
                logger.info(f"[JOB] {job_id}: prompt_id={prompt_id}")
                self._trigger_callbacks(job_id, job)
            return job

    def list_jobs(
        self,
        status: Optional[JobStatus] = None,
        limit: int = 100,
    ) -> List[JobResult]:
        """List jobs, optionally filtered by status."""
        with self._lock:
            jobs = list(self._jobs.values())

            if status:
                jobs = [j for j in jobs if j.status == status]

            # Sort by creation time, newest first
            jobs.sort(key=lambda j: j.created_at, reverse=True)

            return jobs[:limit]

    def cleanup_old_jobs(self, max_age_seconds: int = 86400) -> int:
        """Remove jobs older than max_age_seconds."""
        with self._lock:
            now = time.time()
            to_remove = [
                job_id for job_id, job in self._jobs.items()
                if now - job.created_at > max_age_seconds
            ]
            for job_id in to_remove:
                del self._jobs[job_id]
            logger.info(f"[JOB] Cleaned up {len(to_remove)} old jobs")
            return len(to_remove)

    def register_callback(self, job_id: str, callback: callable):
        """Register a callback for job status changes."""
        with self._lock:
            if job_id not in self._callbacks:
                self._callbacks[job_id] = []
            self._callbacks[job_id].append(callback)

    def _trigger_callbacks(self, job_id: str, job: JobResult):
        """Trigger registered callbacks for a job."""
        callbacks = self._callbacks.get(job_id, [])
        for callback in callbacks:
            try:
                callback(job)
            except Exception as e:
                logger.error(f"[JOB] Callback error for {job_id}: {e}")

    def get_stats(self) -> Dict[str, int]:
        """Get job statistics."""
        with self._lock:
            stats = {status.value: 0 for status in JobStatus}
            for job in self._jobs.values():
                stats[job.status.value] += 1
            stats["total"] = len(self._jobs)
            return stats