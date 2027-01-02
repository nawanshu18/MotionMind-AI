"""
tests/test_engine.py
====================

Unit tests for VideoEngine — Phase 7.

All generation tests use DRY_RUN=true or mock the sub-components.
No ComfyUI or model weights required.
"""

import pytest
from unittest.mock import MagicMock, patch


# ─────────────────────────────────────────────────────────────
# Engine instantiation
# ─────────────────────────────────────────────────────────────

class TestVideoEngineImport:
    def test_engine_importable(self):
        from video_engine.engine import VideoEngine
        assert VideoEngine is not None

    def test_engine_instantiable(self):
        from video_engine.engine import VideoEngine
        engine = VideoEngine()
        assert engine is not None

    def test_get_engine_status_returns_dict(self):
        from video_engine.engine import VideoEngine
        engine = VideoEngine()
        status = engine.get_engine_status()
        assert isinstance(status, dict)
        assert status["phase"] == 12
        assert "comfyui_url" in status
        assert "active_model" in status
        assert "workflows_available" in status

    def test_engine_status_shows_active_model(self):
        from video_engine.engine import VideoEngine
        engine = VideoEngine()
        status = engine.get_engine_status()
        assert "Wan" in status["active_model"]
        # Active model is Wan 2.1 T2V-1.3B — the model with a validated workflow
        assert "Wan 2.1 T2V-1.3B" == status["active_model"]

    def test_engine_check_comfyui_returns_false_when_down(self):
        from video_engine.engine import VideoEngine
        engine = VideoEngine()
        # ComfyUI is not running in test environment
        result = engine.check_comfyui_connection()
        assert result is False


# ─────────────────────────────────────────────────────────────
# Input validation (Pydantic contracts)
# ─────────────────────────────────────────────────────────────

class TestGenerationRequestValidation:
    def test_valid_request_accepted(self):
        from video_engine.models import GenerationRequest
        req = GenerationRequest(
            prompt="Mountain sunrise", duration=5.0,
            width=832, height=480, fps=16,
        )
        assert req.prompt == "Mountain sunrise"

    def test_empty_prompt_rejected(self):
        from video_engine.models import GenerationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GenerationRequest(prompt="", duration=5)

    def test_width_not_divisible_by_8_rejected(self):
        from video_engine.models import GenerationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GenerationRequest(prompt="Test", width=833)

    def test_height_not_divisible_by_8_rejected(self):
        from video_engine.models import GenerationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GenerationRequest(prompt="Test", height=481)

    def test_duration_below_minimum_rejected(self):
        from video_engine.models import GenerationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GenerationRequest(prompt="Test", duration=0.5)

    def test_duration_above_maximum_rejected(self):
        from video_engine.models import GenerationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GenerationRequest(prompt="Test", duration=31.0)

    def test_negative_seed_minus_one_accepted(self):
        from video_engine.models import GenerationRequest
        req = GenerationRequest(prompt="Test", seed=-1)
        assert req.seed == -1

    def test_invalid_seed_below_minus_one_rejected(self):
        from video_engine.models import GenerationRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GenerationRequest(prompt="Test", seed=-2)


class TestImageToVideoRequestValidation:
    def test_missing_image_rejected(self):
        from video_engine.models import ImageToVideoRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            ImageToVideoRequest(
                image_path="nonexistent_image.png",
                motion_prompt="Slow pan right",
            )

    def test_empty_motion_prompt_rejected(self, tmp_path):
        from video_engine.models import ImageToVideoRequest
        from pydantic import ValidationError
        img = tmp_path / "test.png"
        img.write_bytes(b"\x89PNG\r\n")
        with pytest.raises(ValidationError):
            ImageToVideoRequest(image_path=str(img), motion_prompt="")


class TestProjectScenesValidation:
    def test_valid_project_accepted(self):
        from video_engine.models import ProjectScenes
        project = ProjectScenes(
            project_id="demo_001",
            scenes=[
                {"scene_id": 1, "prompt": "Mountain sunrise", "duration": 5},
                {"scene_id": 2, "prompt": "Waterfall in forest", "duration": 5},
            ],
        )
        assert len(project.scenes) == 2

    def test_duplicate_scene_ids_rejected(self):
        from video_engine.models import ProjectScenes
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            ProjectScenes(
                project_id="demo_001",
                scenes=[
                    {"scene_id": 1, "prompt": "A", "duration": 5},
                    {"scene_id": 1, "prompt": "B", "duration": 5},
                ],
            )

    def test_project_defaults_applied_to_scenes(self):
        from video_engine.models import ProjectScenes
        project = ProjectScenes(
            project_id="demo_001",
            default_width=1024,
            default_height=576,
            scenes=[{"scene_id": 1, "prompt": "Test scene", "duration": 5}],
        )
        assert project.scenes[0].width == 1024
        assert project.scenes[0].height == 576

    def test_empty_scenes_rejected(self):
        from video_engine.models import ProjectScenes
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            ProjectScenes(project_id="demo_001", scenes=[])


class TestGenerationResult:
    def test_default_result_is_pending(self):
        from video_engine.models import GenerationResult, GenerationStatus
        result = GenerationResult()
        assert result.status == GenerationStatus.PENDING

    def test_completed_result_with_path_is_successful(self):
        from video_engine.models import GenerationResult, GenerationStatus
        result = GenerationResult(
            status=GenerationStatus.COMPLETED,
            output_path="outputs/test.mp4",
        )
        assert result.is_successful() is True

    def test_failed_result_is_not_successful(self):
        from video_engine.models import GenerationResult, GenerationStatus
        result = GenerationResult(
            status=GenerationStatus.FAILED,
            error="ComfyUI returned an error",
        )
        assert result.is_successful() is False

    def test_result_serialises_to_dict(self):
        from video_engine.models import GenerationResult
        result = GenerationResult()
        d = result.to_dict()
        assert isinstance(d, dict)
        assert "job_id" in d
        assert "status" in d
        assert "output_path" in d


# ─────────────────────────────────────────────────────────────
# DRY_RUN mode (no ComfyUI needed)
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_generate_video_dry_run_returns_completed():
    """DRY_RUN=true must return a COMPLETED result without contacting ComfyUI."""
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus
    from video_engine import config

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        engine = VideoEngine()
        result = engine.generate_video(prompt="Test dry run")
        assert result.status == GenerationStatus.COMPLETED
        assert result.output_path is not None
        assert result.metadata is not None
    finally:
        config.settings.dry_run = original


@pytest.mark.unit
def test_generate_video_from_image_dry_run(tmp_path):
    """DRY_RUN=true for image-to-video must return COMPLETED."""
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus
    from video_engine import config

    img = tmp_path / "frame.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        engine = VideoEngine()
        result = engine.generate_video_from_image(
            image_path=str(img),
            motion_prompt="Slow pan right",
        )
        assert result.status == GenerationStatus.COMPLETED
    finally:
        config.settings.dry_run = original


@pytest.mark.unit
def test_generate_multiple_scenes_dry_run():
    """DRY_RUN=true for multi-scene must complete all scenes."""
    from video_engine.engine import VideoEngine
    from video_engine import config

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        engine = VideoEngine()
        result = engine.generate_multiple_scenes({
            "project_id": "test_project",
            "scenes": [
                {"scene_id": 1, "prompt": "Scene one", "duration": 5},
                {"scene_id": 2, "prompt": "Scene two", "duration": 4},
            ],
        })
        assert result.total_scenes == 2
        assert result.completed_scenes == 2
        assert result.failed_scenes == 0
        assert len(result.results) == 2
        for r in result.results:
            assert r.is_successful()
            assert r.scene_id in (1, 2)
            assert r.project_id == "test_project"
    finally:
        config.settings.dry_run = original


# ─────────────────────────────────────────────────────────────
# Mocked generation pipeline
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_generate_video_returns_failed_when_comfyui_unreachable():
    """generate_video must return FAILED (not raise) when ComfyUI is down."""
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus
    from video_engine import config

    original = config.settings.dry_run
    config.settings.dry_run = False
    try:
        engine = VideoEngine()
        # Override the generation_manager to simulate connection failure
        mock_gm = MagicMock()
        from video_engine.models import GenerationResult
        mock_gm.submit_and_wait.return_value = GenerationResult(
            status=GenerationStatus.FAILED,
            error="ComfyUI unreachable",
        )
        engine._generation_manager = mock_gm

        result = engine.generate_video(prompt="Test", duration=5, width=832, height=480)
        assert result.status == GenerationStatus.FAILED
        assert result.error is not None
    finally:
        config.settings.dry_run = original


@pytest.mark.unit
def test_generate_video_returns_failed_on_bad_workflow():
    """generate_video must return FAILED when workflow file is missing."""
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus
    from video_engine import config

    original = config.settings.dry_run
    config.settings.dry_run = False
    try:
        engine = VideoEngine()
        result = engine.generate_video(
            prompt="Test",
            workflow_name="this_workflow_does_not_exist_xyz",
        )
        assert result.status == GenerationStatus.FAILED
        assert result.error is not None
    finally:
        config.settings.dry_run = original


@pytest.mark.unit
def test_multi_scene_continues_after_one_failure():
    """Multi-scene generation must continue processing remaining scenes after a failure."""
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus
    from video_engine import config

    original = config.settings.dry_run
    config.settings.dry_run = False
    try:
        engine = VideoEngine()

        call_count = [0]
        original_gv = engine.generate_video

        def mock_generate_video(**kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                from video_engine.models import GenerationResult
                return GenerationResult(
                    status=GenerationStatus.FAILED,
                    error="Simulated failure on scene 1",
                )
            # Scene 2 returns dry-run style success
            from video_engine.models import GenerationResult, VideoMetadata
            return GenerationResult(
                status=GenerationStatus.COMPLETED,
                output_path="outputs/scene_002_test.mp4",
                metadata=VideoMetadata(duration=5.0, width=832, height=480, fps=16.0),
            )

        engine.generate_video = lambda prompt, **kw: mock_generate_video(**{"prompt": prompt, **kw})

        result = engine.generate_multiple_scenes({
            "project_id": "test_proj",
            "scenes": [
                {"scene_id": 1, "prompt": "Scene one", "duration": 5},
                {"scene_id": 2, "prompt": "Scene two", "duration": 5},
            ],
        })

        assert result.total_scenes == 2
        assert result.failed_scenes == 1
        assert result.completed_scenes == 1
    finally:
        config.settings.dry_run = original


# ─────────────────────────────────────────────────────────────
# GenerationManager unit tests
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_generation_manager_returns_failed_on_connect_error():
    from video_engine.generation_manager import GenerationManager
    from video_engine.models import GenerationStatus

    mock_client = MagicMock()
    mock_client.submit_prompt.side_effect = ConnectionError("refused")

    gm = GenerationManager(mock_client, max_retries=1, poll_interval=0.01, timeout=5)
    result = gm.submit_and_wait(
        {"prompt": {"1": {}}, "client_id": "test"},
        job_id="test-job-id",
    )

    assert result.status == GenerationStatus.FAILED
    assert "unreachable" in result.error.lower()


@pytest.mark.unit
def test_generation_manager_returns_failed_on_timeout():
    from video_engine.generation_manager import GenerationManager
    from video_engine.models import GenerationStatus

    mock_client = MagicMock()
    mock_client.submit_prompt.return_value = "prompt-abc"
    mock_client.is_job_complete.return_value = False  # never completes

    gm = GenerationManager(mock_client, max_retries=0, poll_interval=0.01, timeout=0.05)
    result = gm.submit_and_wait(
        {"prompt": {"1": {}}, "client_id": "test"},
        job_id="timeout-job",
    )

    assert result.status == GenerationStatus.FAILED
    assert "timeout" in result.error.lower() or "did not complete" in result.error.lower()


@pytest.mark.unit
def test_generation_manager_retries_on_connect_error():
    from video_engine.generation_manager import GenerationManager
    from video_engine.models import GenerationStatus
    import time

    mock_client = MagicMock()
    # First call fails, second succeeds
    mock_client.submit_prompt.side_effect = [
        ConnectionError("refused"),
        "prompt-retry-success",
    ]
    mock_client.is_job_complete.return_value = True
    mock_client.get_history.return_value = {
        "outputs": {"5": {"videos": [{"filename": "out.mp4", "subfolder": "", "type": "output"}]}},
        "status": {"completed": True, "messages": []},
    }
    mock_client.get_output_files.return_value = [
        {"filename": "out.mp4", "subfolder": "", "type": "output"}
    ]

    gm = GenerationManager(mock_client, max_retries=2, poll_interval=0.01, timeout=10)
    result = gm.submit_and_wait(
        {"prompt": {"1": {}}, "client_id": "test"},
        job_id="retry-job",
    )

    assert mock_client.submit_prompt.call_count == 2
    assert result.status == GenerationStatus.COMPLETED
