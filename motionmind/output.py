"""
MotionMind AI - Output Management
"""
import shutil
import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class OutputInfo:
    """Information about a generated output file."""
    path: Path
    filename: str
    file_type: str  # video, image, gif
    size_bytes: int
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": str(self.path),
            "filename": self.filename,
            "file_type": self.file_type,
            "size_bytes": self.size_bytes,
            "size_mb": round(self.size_bytes / (1024 * 1024), 2),
            "created_at": self.created_at.isoformat(),
            "metadata": self.metadata,
        }


class OutputManager:
    """Manages generated outputs with organization and metadata."""

    def __init__(
        self,
        base_output_dir: Path = Path("outputs"),
        organize_by_date: bool = True,
        organize_by_type: bool = True,
    ):
        self.base_output_dir = Path(base_output_dir)
        self.organize_by_date = organize_by_date
        self.organize_by_type = organize_by_type

        self.base_output_dir.mkdir(parents=True, exist_ok=True)

    def _get_output_dir(self, file_type: str) -> Path:
        """Determine output directory based on organization settings."""
        output_dir = self.base_output_dir

        if self.organize_by_date:
            date_str = datetime.now().strftime("%Y-%m-%d")
            output_dir = output_dir / date_str

        if self.organize_by_type:
            output_dir = output_dir / file_type

        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir

    def save_output(
        self,
        source_path: Path,
        file_type: str,
        job_id: str,
        custom_name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> OutputInfo:
        """Save/move an output file to organized location."""
        if not source_path.exists():
            raise FileNotFoundError(f"Source file not found: {source_path}")

        output_dir = self._get_output_dir(file_type)

        # Generate filename
        if custom_name:
            filename = custom_name
        else:
            timestamp = datetime.now().strftime("%H%M%S")
            ext = source_path.suffix
            filename = f"{job_id}_{timestamp}{ext}"

        # Handle duplicates
        dest_path = output_dir / filename
        counter = 1
        while dest_path.exists():
            stem = Path(filename).stem
            ext = Path(filename).suffix
            dest_path = output_dir / f"{stem}_{counter}{ext}"
            counter += 1

        # Move file
        shutil.move(str(source_path), str(dest_path))

        # Create OutputInfo
        stat = dest_path.stat()
        output_info = OutputInfo(
            path=dest_path,
            filename=dest_path.name,
            file_type=file_type,
            size_bytes=stat.st_size,
            metadata=metadata or {},
        )

        # Save metadata sidecar
        meta_path = dest_path.with_suffix(dest_path.suffix + ".json")
        meta_path.write_text(json.dumps(output_info.to_dict(), indent=2))

        logger.info(f"[OUTPUT] Saved: {dest_path} ({output_info.size_bytes / (1024*1024):.2f} MB)")
        return output_info

    def save_outputs(
        self,
        source_paths: List[Path],
        file_type: str,
        job_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[OutputInfo]:
        """Save multiple output files."""
        results = []
        for i, src in enumerate(source_paths):
            custom_name = f"{job_id}_{i+1}{src.suffix}" if len(source_paths) > 1 else None
            results.append(self.save_output(src, file_type, job_id, custom_name, metadata))
        return results

    def list_outputs(
        self,
        file_type: Optional[str] = None,
        job_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[OutputInfo]:
        """List outputs with optional filters."""
        results = []

        search_dirs = [self.base_output_dir]
        if file_type and self.organize_by_type:
            # Search in type-specific subdirs
            for date_dir in self.base_output_dir.iterdir():
                if date_dir.is_dir():
                    type_dir = date_dir / file_type
                    if type_dir.exists():
                        search_dirs.append(type_dir)
        else:
            search_dirs = [self.base_output_dir]
            # Add all subdirs
            for date_dir in self.base_output_dir.iterdir():
                if date_dir.is_dir():
                    search_dirs.append(date_dir)
                    for type_dir in date_dir.iterdir():
                        if type_dir.is_dir():
                            search_dirs.append(type_dir)

        for search_dir in search_dirs:
            for file_path in search_dir.iterdir():
                if file_path.is_file() and file_path.suffix != ".json":
                    # Try to load metadata
                    meta_path = file_path.with_suffix(file_path.suffix + ".json")
                    metadata = {}
                    if meta_path.exists():
                        try:
                            metadata = json.loads(meta_path.read_text())
                        except json.JSONDecodeError:
                            pass

                    # Filter by job_id if specified
                    if job_id and job_id not in file_path.name:
                        continue

                    # Filter by file_type if specified
                    ext_type = self._guess_type(file_path)
                    if file_type and ext_type != file_type:
                        continue

                    stat = file_path.stat()
                    results.append(OutputInfo(
                        path=file_path,
                        filename=file_path.name,
                        file_type=ext_type,
                        size_bytes=stat.st_size,
                        created_at=datetime.fromtimestamp(stat.st_ctime),
                        metadata=metadata,
                    ))

        # Sort by creation time, newest first
        results.sort(key=lambda x: x.created_at, reverse=True)
        return results[:limit]

    def _guess_type(self, path: Path) -> str:
        """Guess file type from extension."""
        ext = path.suffix.lower()
        if ext in [".mp4", ".mov", ".avi", ".mkv", ".webm"]:
            return "video"
        elif ext in [".gif"]:
            return "gif"
        elif ext in [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"]:
            return "image"
        return "unknown"

    def get_output_info(self, path: Path) -> Optional[OutputInfo]:
        """Get detailed info for a specific output file."""
        if not path.exists():
            return None

        meta_path = path.with_suffix(path.suffix + ".json")
        metadata = {}
        if meta_path.exists():
            try:
                metadata = json.loads(meta_path.read_text())
            except json.JSONDecodeError:
                pass

        stat = path.stat()
        return OutputInfo(
            path=path,
            filename=path.name,
            file_type=self._guess_type(path),
            size_bytes=stat.st_size,
            created_at=datetime.fromtimestamp(stat.st_ctime),
            metadata=metadata,
        )

    def delete_output(self, path: Path) -> bool:
        """Delete an output file and its metadata."""
        try:
            if path.exists():
                path.unlink()
            meta_path = path.with_suffix(path.suffix + ".json")
            if meta_path.exists():
                meta_path.unlink()
            logger.info(f"[OUTPUT] Deleted: {path}")
            return True
        except Exception as e:
            logger.error(f"[OUTPUT] Delete failed: {e}")
            return False

    def cleanup_old_outputs(self, max_age_days: int = 30) -> int:
        """Remove outputs older than max_age_days."""
        import time
        cutoff = time.time() - (max_age_days * 86400)
        deleted = 0

        for file_path in self.base_output_dir.rglob("*"):
            if file_path.is_file() and file_path.suffix != ".json":
                if file_path.stat().st_ctime < cutoff:
                    self.delete_output(file_path)
                    deleted += 1

        logger.info(f"[OUTPUT] Cleaned up {deleted} old files")
        return deleted

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        total_size = 0
        file_count = 0
        type_counts = {"video": 0, "image": 0, "gif": 0, "unknown": 0}
        type_sizes = {"video": 0, "image": 0, "gif": 0, "unknown": 0}

        for file_path in self.base_output_dir.rglob("*"):
            if file_path.is_file() and file_path.suffix != ".json":
                stat = file_path.stat()
                total_size += stat.st_size
                file_count += 1

                ftype = self._guess_type(file_path)
                type_counts[ftype] += 1
                type_sizes[ftype] += stat.st_size

        return {
            "total_files": file_count,
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "total_size_gb": round(total_size / (1024 * 1024 * 1024), 2),
            "by_type": {
                k: {"count": type_counts[k], "size_mb": round(type_sizes[k] / (1024 * 1024), 2)}
                for k in type_counts
            },
        }