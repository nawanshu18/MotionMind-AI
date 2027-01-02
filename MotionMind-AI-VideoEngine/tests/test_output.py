"""
tests/test_output.py
====================

Unit tests for OutputManager — Phase 7.
"""

import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch


def test_output_manager_importable():
    from video_engine.output_manager import OutputManager
    assert OutputManager is not None


def test_build_output_filename_with_scene_id():
    from video_engine.output_manager import OutputManager
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        om = OutputManager(comfyui_client=None, output_dir=Path(tmpdir))
        p = om.build_output_filename(job_id="abc12345-0000-0000-0000-000000000000", scene_id=3)
        assert "scene_003" in p.name
        assert p.suffix == ".mp4"


def test_build_output_filename_without_scene_id():
    from video_engine.output_manager import OutputManager
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        om = OutputManager(comfyui_client=None, output_dir=Path(tmpdir))
        p = om.build_output_filename(job_id="abc12345-0000-0000-0000-000000000000")
        assert p.name.startswith("job_")
        assert p.suffix == ".mp4"


def test_validate_output_raises_for_missing_file():
    from video_engine.output_manager import OutputManager
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        om = OutputManager(comfyui_client=None, output_dir=Path(tmpdir))
        with pytest.raises(FileNotFoundError):
            om.validate_output(Path(tmpdir) / "nonexistent.mp4")


@pytest.mark.unit
def test_parse_ffprobe_extracts_video_metadata(tmp_path):
    """_parse_ffprobe must correctly extract duration, width, height, fps, codec."""
    from video_engine.output_manager import OutputManager

    fake_probe = {
        "streams": [{
            "codec_type": "video",
            "codec_name": "h264",
            "width": 832,
            "height": 480,
            "duration": "5.000000",
            "r_frame_rate": "16/1",
            "nb_frames": "80",
        }],
        "format": {"duration": "5.000000", "size": "1234567"},
    }

    fake_file = tmp_path / "fake.mp4"
    fake_file.write_bytes(b"\x00" * 100)

    meta = OutputManager._parse_ffprobe(fake_probe, fake_file)

    assert meta.codec == "h264"
    assert meta.width == 832
    assert meta.height == 480
    assert abs(meta.duration - 5.0) < 0.01
    assert abs(meta.fps - 16.0) < 0.01
    assert meta.frame_count == 80
    assert meta.file_size == 100  # from actual file, not probe


@pytest.mark.unit
def test_parse_ffprobe_handles_fractional_fps(tmp_path):
    """24000/1001 fps (NTSC 23.976) must parse correctly."""
    from video_engine.output_manager import OutputManager

    fake_probe = {
        "streams": [{
            "codec_type": "video",
            "codec_name": "h264",
            "width": 1280,
            "height": 720,
            "duration": "5.005",
            "r_frame_rate": "24000/1001",
            "nb_frames": "120",
        }],
        "format": {},
    }

    fake_file = tmp_path / "fake.mp4"
    fake_file.write_bytes(b"\x00" * 50)

    meta = OutputManager._parse_ffprobe(fake_probe, fake_file)
    assert meta.fps is not None
    assert abs(meta.fps - 23.976) < 0.01


@pytest.mark.unit
def test_parse_ffprobe_handles_missing_video_stream(tmp_path):
    """If no video stream exists, metadata fields should be None."""
    from video_engine.output_manager import OutputManager

    fake_probe = {"streams": [], "format": {}}
    fake_file = tmp_path / "fake.mp4"
    fake_file.write_bytes(b"\x00" * 10)

    meta = OutputManager._parse_ffprobe(fake_probe, fake_file)
    assert meta.codec is None
    assert meta.width is None
    assert meta.fps is None


@pytest.mark.unit
def test_run_ffprobe_raises_when_not_on_path(tmp_path):
    """_run_ffprobe must raise RuntimeError when ffprobe is not installed."""
    from video_engine.output_manager import OutputManager
    from unittest.mock import patch
    import subprocess

    fake_file = tmp_path / "fake.mp4"
    fake_file.write_bytes(b"\x00" * 10)

    with patch("subprocess.run", side_effect=FileNotFoundError("ffprobe not found")):
        with pytest.raises(RuntimeError, match="FFprobe not found"):
            OutputManager._run_ffprobe(fake_file)


@pytest.mark.unit
def test_retrieve_output_calls_client_download(tmp_path):
    """retrieve_output must delegate to client.download_output."""
    from video_engine.output_manager import OutputManager

    mock_client = MagicMock()

    def fake_download(filename, subfolder, save_path, **kwargs):
        save_path.write_bytes(b"\x00" * 500)
        return save_path

    mock_client.download_output.side_effect = fake_download

    om = OutputManager(comfyui_client=mock_client, output_dir=tmp_path)
    path = om.retrieve_output(
        comfyui_filename="ComfyUI_00001_.mp4",
        subfolder="",
        job_id="abc12345-0000-0000-0000-000000000000",
    )

    mock_client.download_output.assert_called_once()
    assert path.exists()


@pytest.mark.unit
def test_log_discrepancies_empty_when_matching():
    from video_engine.output_manager import OutputManager
    from video_engine.models import VideoMetadata

    om = OutputManager(comfyui_client=None)
    meta = VideoMetadata(duration=5.0, width=832, height=480, fps=16.0)
    issues = om.log_discrepancies(meta, 832, 480, 5.0, 16)
    assert issues == []


@pytest.mark.unit
def test_log_discrepancies_reports_width_mismatch():
    from video_engine.output_manager import OutputManager
    from video_engine.models import VideoMetadata

    om = OutputManager(comfyui_client=None)
    meta = VideoMetadata(duration=5.0, width=800, height=480, fps=16.0)
    issues = om.log_discrepancies(meta, 832, 480, 5.0, 16)
    assert any("Width" in i for i in issues)


@pytest.mark.unit
def test_ffprobe_called_for_existing_file(tmp_path):
    """validate_output must call _run_ffprobe and return VideoMetadata."""
    from video_engine.output_manager import OutputManager

    fake_file = tmp_path / "output.mp4"
    fake_file.write_bytes(b"\x00" * 1000)

    fake_probe = {
        "streams": [{
            "codec_type": "video",
            "codec_name": "h264",
            "width": 832,
            "height": 480,
            "duration": "5.0",
            "r_frame_rate": "16/1",
            "nb_frames": "80",
        }],
        "format": {},
    }

    with patch.object(OutputManager, "_run_ffprobe", return_value=fake_probe):
        om = OutputManager(comfyui_client=None, output_dir=tmp_path)
        meta = om.validate_output(fake_file)

    assert meta.width == 832
    assert meta.codec == "h264"
