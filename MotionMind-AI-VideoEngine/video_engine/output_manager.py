"""
video_engine/output_manager.py
===============================

Output file retrieval and validation — Phase 7.

Downloads the generated video from ComfyUI via GET /view, saves it
to outputs/ with a structured filename, runs FFprobe to extract
verified metadata, and returns a populated VideoMetadata.

FFprobe is the only video tool used here. No editing, merging,
transcoding, or audio operations are performed (those are Jayesh's scope).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Optional

from video_engine.config import settings
from video_engine.logger import get_logger
from video_engine.models import VideoMetadata

log = get_logger(__name__)


class OutputManager:
    """
    Downloads and validates generated video files from ComfyUI.

    Parameters
    ----------
    comfyui_client:
        Initialised ComfyUIClient.
    output_dir:
        Local directory to save generated files.
        Defaults to settings.output_dir (outputs/).
    """

    def __init__(
        self,
        comfyui_client,
        output_dir: Optional[Path] = None,
    ) -> None:
        self._client = comfyui_client
        self._output_dir = output_dir or settings.output_dir
        self._output_dir.mkdir(parents=True, exist_ok=True)
        log.debug("OutputManager ready | output_dir=%s", self._output_dir)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def retrieve_output(
        self,
        comfyui_filename: str,
        subfolder: str,
        job_id: str,
        scene_id: Optional[int] = None,
    ) -> Path:
        """
        Download a generated video from ComfyUI and save it locally.

        Parameters
        ----------
        comfyui_filename:
            Filename from the ComfyUI history response (e.g. "ComfyUI_00001_.mp4").
        subfolder:
            Subfolder within ComfyUI's output directory (often empty string).
        job_id:
            Internal job UUID — used to build the local filename.
        scene_id:
            Scene number, present for multi-scene projects.

        Returns
        -------
        Path  — local path where the file was saved.

        Raises
        ------
        ConnectionError  — ComfyUI unreachable during download.
        RuntimeError     — Download failed or file was empty.
        """
        save_path = self.build_output_filename(job_id, scene_id)

        log.info(
            "Retrieving output | comfyui_file=%s | save_to=%s",
            comfyui_filename,
            save_path.name,
        )

        self._client.download_output(
            filename=comfyui_filename,
            subfolder=subfolder,
            save_path=save_path,
        )

        log.info(
            "Output saved | %s | %.1f KB",
            save_path.name,
            save_path.stat().st_size / 1024,
        )
        return save_path

    def validate_output(self, file_path: Path) -> VideoMetadata:
        """
        Validate a generated video file using FFprobe.

        All metadata values come from what FFprobe actually measures —
        not from generation request parameters.

        Parameters
        ----------
        file_path:  Path to the generated video file.

        Returns
        -------
        VideoMetadata  — populated with measured values.

        Raises
        ------
        FileNotFoundError  — file does not exist.
        RuntimeError       — FFprobe not found, failed, or returned no data.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Generated file not found: {file_path}")

        log.info("Validating with FFprobe: %s", file_path.name)

        probe = self._run_ffprobe(file_path)
        return self._parse_ffprobe(probe, file_path)

    def retrieve_and_validate(
        self,
        comfyui_filename: str,
        subfolder: str,
        job_id: str,
        scene_id: Optional[int] = None,
    ) -> tuple[Path, VideoMetadata]:
        """
        Convenience: download and validate in one call.

        Returns (local_path, metadata).
        """
        path = self.retrieve_output(comfyui_filename, subfolder, job_id, scene_id)
        metadata = self.validate_output(path)
        return path, metadata

    # ------------------------------------------------------------------
    # Filename construction
    # ------------------------------------------------------------------

    def build_output_filename(
        self,
        job_id: str,
        scene_id: Optional[int] = None,
    ) -> Path:
        """
        Build a structured local filename for a generation job.

        Patterns:
            With scene: outputs/scene_003_abc12345.mp4
            Without:    outputs/job_abc12345.mp4
        """
        short_id = job_id[:8]
        if scene_id is not None:
            name = f"scene_{scene_id:03d}_{short_id}.mp4"
        else:
            name = f"job_{short_id}.mp4"
        return self._output_dir / name

    # ------------------------------------------------------------------
    # FFprobe
    # ------------------------------------------------------------------

    @staticmethod
    def _run_ffprobe(file_path: Path) -> dict:
        """
        Run FFprobe and return the parsed JSON output.

        Command used:
            ffprobe -v quiet -print_format json -show_streams -show_format <file>

        Raises
        ------
        RuntimeError  — FFprobe not on PATH, process error, or non-JSON output.
        """
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_streams",
            "-show_format",
            str(file_path),
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )
        except FileNotFoundError:
            raise RuntimeError(
                "FFprobe not found on PATH. "
                "Install FFmpeg from https://ffmpeg.org/download.html "
                "and ensure it is on your system PATH."
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFprobe timed out inspecting: {file_path}")

        if result.returncode != 0:
            raise RuntimeError(
                f"FFprobe exited {result.returncode}. "
                f"stderr: {result.stderr.strip()[:300]}"
            )

        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"FFprobe output was not valid JSON: {exc}\n"
                f"stdout: {result.stdout[:200]}"
            )

    @staticmethod
    def _parse_ffprobe(probe: dict, file_path: Path) -> VideoMetadata:
        """
        Parse FFprobe JSON output into a VideoMetadata instance.

        Picks the first video stream. Falls back gracefully when fields
        are missing or unreadable.
        """
        streams = probe.get("streams", [])
        fmt = probe.get("format", {})

        # Find the first video stream
        video_stream = next(
            (s for s in streams if s.get("codec_type") == "video"),
            None,
        )

        duration: Optional[float] = None
        width: Optional[int] = None
        height: Optional[int] = None
        fps: Optional[float] = None
        codec: Optional[str] = None
        frame_count: Optional[int] = None

        if video_stream:
            codec = video_stream.get("codec_name")
            width = video_stream.get("width")
            height = video_stream.get("height")

            # Duration: prefer stream-level, fall back to format-level
            raw_dur = video_stream.get("duration") or fmt.get("duration")
            if raw_dur:
                try:
                    duration = float(raw_dur)
                except (ValueError, TypeError):
                    pass

            # FPS: r_frame_rate is a fraction string like "16/1" or "24000/1001"
            raw_fps = video_stream.get("r_frame_rate") or video_stream.get("avg_frame_rate")
            if raw_fps and "/" in str(raw_fps):
                try:
                    num, den = raw_fps.split("/")
                    fps_val = float(num) / float(den)
                    fps = round(fps_val, 3) if fps_val > 0 else None
                except (ValueError, ZeroDivisionError):
                    pass

            # Frame count
            raw_frames = video_stream.get("nb_frames")
            if raw_frames:
                try:
                    frame_count = int(raw_frames)
                except (ValueError, TypeError):
                    pass

        # File size from filesystem (more reliable than format.size)
        try:
            file_size = file_path.stat().st_size
        except OSError:
            file_size = None

        metadata = VideoMetadata(
            duration=duration,
            width=width,
            height=height,
            fps=fps,
            codec=codec,
            file_size=file_size,
            frame_count=frame_count,
        )

        log.info(
            "FFprobe result | %s | %dx%d | %.2fs | %.1f fps | %s | %.1f KB",
            codec or "?",
            width or 0,
            height or 0,
            duration or 0,
            fps or 0,
            file_path.name,
            (file_size or 0) / 1024,
        )

        return metadata

    def log_discrepancies(
        self,
        metadata: VideoMetadata,
        requested_width: int,
        requested_height: int,
        requested_duration: float,
        requested_fps: int,
    ) -> list[str]:
        """
        Compare requested vs. actual output properties and return a list
        of discrepancy strings. Empty list means output matches request.

        This is informational only — discrepancies are expected and normal
        for video diffusion models.
        """
        issues = []

        if metadata.width and metadata.width != requested_width:
            issues.append(
                f"Width: requested {requested_width}px, got {metadata.width}px"
            )
        if metadata.height and metadata.height != requested_height:
            issues.append(
                f"Height: requested {requested_height}px, got {metadata.height}px"
            )
        if metadata.duration:
            diff = abs(metadata.duration - requested_duration)
            if diff > 0.5:  # allow 0.5s tolerance
                issues.append(
                    f"Duration: requested {requested_duration:.1f}s, "
                    f"got {metadata.duration:.2f}s"
                )
        if metadata.fps and abs(metadata.fps - requested_fps) > 0.1:
            issues.append(
                f"FPS: requested {requested_fps}, got {metadata.fps:.1f}"
            )

        if issues:
            log.warning("Output discrepancies detected: %s", issues)
        return issues
