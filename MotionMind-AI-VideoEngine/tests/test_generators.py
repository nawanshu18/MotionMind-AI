"""
tests/test_generators.py
=========================

Unit tests for TextToVideoGenerator, ImageToVideoGenerator,
and MultiSceneGenerator — Phase 11.

All tests use mocks. No ComfyUI or GPU required.
"""

import pytest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def _make_completed_result(job_id=None, scene_id=None):
    """Return a GenerationResult that looks like a completed ComfyUI job."""
    from video_engine.models import GenerationResult, GenerationStatus, VideoMetadata
    r = GenerationResult(
        job_id=job_id or str(uuid.uuid4()),
        scene_id=scene_id,
        status=GenerationStatus.COMPLETED,
        output_path="outputs/fake_output.mp4",
        metadata=VideoMetadata(
            duration=5.0, width=832, height=480,
            fps=16.0, codec="h264", file_size=500000,
        ),
    )
    r._comfyui_output_files = [  # type: ignore[attr-defined]
        {"filename": "ComfyUI_00001_.mp4", "subfolder": "", "type": "output"}
    ]
    return r


def _make_failed_result(error="timeout"):
    from video_engine.models import GenerationResult, GenerationStatus
    return GenerationResult(status=GenerationStatus.FAILED, error=error)


def _make_metadata():
    from video_engine.models import VideoMetadata
    return VideoMetadata(
        duration=5.0, width=832, height=480, fps=16.0,
        codec="h264", file_size=500000, frame_count=80,
    )


# ─────────────────────────────────────────────────────────────
# TextToVideoGenerator
# ─────────────────────────────────────────────────────────────

class TestTextToVideoGenerator:

    def _make_generator(self, gm_result=None, om_path=None, om_meta=None):
        """Build a TextToVideoGenerator with fully mocked dependencies."""
        from video_engine.text_to_video import TextToVideoGenerator
        from video_engine.models import GenerationRequest

        wm = MagicMock()
        wm.build_text_to_video_payload.return_value = {
            "prompt": {"1": {}}, "client_id": "test-client"
        }

        gm = MagicMock()
        gm.submit_and_wait.return_value = gm_result or _make_completed_result()

        om = MagicMock()
        path = Path(om_path or "outputs/job_abc12345.mp4")
        meta = om_meta or _make_metadata()
        om.retrieve_and_validate.return_value = (path, meta)
        om.log_discrepancies.return_value = []

        return TextToVideoGenerator(wm, gm, om), wm, gm, om

    def test_generate_returns_completed_on_success(self):
        from video_engine.models import GenerationRequest, GenerationStatus
        gen, wm, gm, om = self._make_generator()
        req = GenerationRequest(prompt="Mountain sunrise", duration=5, width=832, height=480, fps=16)
        result = gen.generate(req)
        assert result.status == GenerationStatus.COMPLETED
        assert result.output_path is not None
        assert result.metadata is not None

    def test_generate_calls_workflow_manager(self):
        from video_engine.models import GenerationRequest
        gen, wm, gm, om = self._make_generator()
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        gen.generate(req)
        wm.build_text_to_video_payload.assert_called_once()

    def test_generate_calls_generation_manager(self):
        from video_engine.models import GenerationRequest
        gen, wm, gm, om = self._make_generator()
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        gen.generate(req)
        gm.submit_and_wait.assert_called_once()

    def test_generate_calls_output_manager_on_success(self):
        from video_engine.models import GenerationRequest
        gen, wm, gm, om = self._make_generator()
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        gen.generate(req)
        om.retrieve_and_validate.assert_called_once()

    def test_generate_returns_failed_on_workflow_error(self):
        from video_engine.text_to_video import TextToVideoGenerator
        from video_engine.models import GenerationRequest, GenerationStatus

        wm = MagicMock()
        wm.build_text_to_video_payload.side_effect = FileNotFoundError("workflow missing")
        gm = MagicMock()
        om = MagicMock()

        gen = TextToVideoGenerator(wm, gm, om)
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        result = gen.generate(req)

        assert result.status == GenerationStatus.FAILED
        assert "workflow" in result.error.lower()
        gm.submit_and_wait.assert_not_called()

    def test_generate_returns_failed_when_generation_fails(self):
        from video_engine.models import GenerationRequest, GenerationStatus
        gen, wm, gm, om = self._make_generator(gm_result=_make_failed_result("timeout"))
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        result = gen.generate(req)
        assert result.status == GenerationStatus.FAILED
        om.retrieve_and_validate.assert_not_called()

    def test_generate_returns_failed_when_no_output_files(self):
        from video_engine.models import GenerationRequest, GenerationStatus, GenerationResult
        from video_engine.text_to_video import TextToVideoGenerator

        wm = MagicMock()
        wm.build_text_to_video_payload.return_value = {"prompt": {}, "client_id": "x"}

        completed_no_files = GenerationResult(status=GenerationStatus.COMPLETED)
        # No _comfyui_output_files attached
        gm = MagicMock()
        gm.submit_and_wait.return_value = completed_no_files
        om = MagicMock()

        gen = TextToVideoGenerator(wm, gm, om)
        from video_engine.models import GenerationRequest
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        result = gen.generate(req)

        assert result.status == GenerationStatus.FAILED
        assert "no output files" in result.error.lower()

    def test_generate_propagates_scene_and_project_id(self):
        from video_engine.models import GenerationRequest
        gen, wm, gm, om = self._make_generator()
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        result = gen.generate(req, scene_id=3, project_id="proj_001")
        assert result.scene_id == 3
        assert result.project_id == "proj_001"

    def test_generate_logs_discrepancies(self):
        from video_engine.models import GenerationRequest
        gen, wm, gm, om = self._make_generator()
        om.log_discrepancies.return_value = ["Width mismatch"]
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        result = gen.generate(req)
        om.log_discrepancies.assert_called_once()
        # Result is still COMPLETED — discrepancies are informational only
        from video_engine.models import GenerationStatus
        assert result.status == GenerationStatus.COMPLETED

    def test_generate_returns_failed_on_output_retrieval_error(self):
        from video_engine.text_to_video import TextToVideoGenerator
        from video_engine.models import GenerationRequest, GenerationStatus

        wm = MagicMock()
        wm.build_text_to_video_payload.return_value = {"prompt": {}, "client_id": "x"}
        gm = MagicMock()
        gm.submit_and_wait.return_value = _make_completed_result()
        om = MagicMock()
        om.retrieve_and_validate.side_effect = RuntimeError("download failed")

        gen = TextToVideoGenerator(wm, gm, om)
        req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
        result = gen.generate(req)

        assert result.status == GenerationStatus.FAILED
        assert "retrieval" in result.error.lower()


# ─────────────────────────────────────────────────────────────
# ImageToVideoGenerator
# ─────────────────────────────────────────────────────────────

class TestImageToVideoGenerator:

    def _make_generator(self, gm_result=None, upload_name="uploaded.png",
                        upload_error=None, om_path=None, om_meta=None):
        from video_engine.image_to_video import ImageToVideoGenerator

        client = MagicMock()
        if upload_error:
            client.upload_image.side_effect = upload_error
        else:
            client.upload_image.return_value = upload_name

        wm = MagicMock()
        wm.build_image_to_video_payload.return_value = {
            "prompt": {"1": {}}, "client_id": "test-client"
        }

        gm = MagicMock()
        gm.submit_and_wait.return_value = gm_result or _make_completed_result()

        om = MagicMock()
        path = Path(om_path or "outputs/job_abc12345.mp4")
        meta = om_meta or _make_metadata()
        om.retrieve_and_validate.return_value = (path, meta)
        om.log_discrepancies.return_value = []

        return ImageToVideoGenerator(client, wm, gm, om), client, wm, gm, om

    def test_generate_returns_completed_on_success(self, tmp_path):
        from video_engine.models import ImageToVideoRequest, GenerationStatus
        gen, client, wm, gm, om = self._make_generator()

        img = tmp_path / "frame.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        req = ImageToVideoRequest(image_path=str(img), motion_prompt="Pan right", duration=5)
        result = gen.generate(req)

        assert result.status == GenerationStatus.COMPLETED
        assert result.output_path is not None
        client.upload_image.assert_called_once()

    def test_generate_returns_failed_on_upload_error(self, tmp_path):
        from video_engine.models import ImageToVideoRequest, GenerationStatus
        gen, client, wm, gm, om = self._make_generator(
            upload_error=ConnectionError("ComfyUI unreachable")
        )

        img = tmp_path / "frame.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        req = ImageToVideoRequest(image_path=str(img), motion_prompt="Pan right", duration=5)
        result = gen.generate(req)

        assert result.status == GenerationStatus.FAILED
        assert "upload" in result.error.lower()
        wm.build_image_to_video_payload.assert_not_called()
        gm.submit_and_wait.assert_not_called()

    def test_generate_injects_uploaded_name_into_workflow(self, tmp_path):
        from video_engine.models import ImageToVideoRequest
        gen, client, wm, gm, om = self._make_generator(upload_name="stored_frame_001.png")

        img = tmp_path / "frame.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        req = ImageToVideoRequest(image_path=str(img), motion_prompt="Zoom in", duration=5)
        gen.generate(req)

        call_kwargs = wm.build_image_to_video_payload.call_args
        assert call_kwargs.kwargs.get("uploaded_image_name") == "stored_frame_001.png" or \
               "stored_frame_001.png" in str(call_kwargs)

    def test_generate_returns_failed_on_workflow_error(self, tmp_path):
        from video_engine.image_to_video import ImageToVideoGenerator
        from video_engine.models import ImageToVideoRequest, GenerationStatus

        client = MagicMock()
        client.upload_image.return_value = "img.png"
        wm = MagicMock()
        wm.build_image_to_video_payload.side_effect = FileNotFoundError("no i2v workflow")
        gm = MagicMock()
        om = MagicMock()

        gen = ImageToVideoGenerator(client, wm, gm, om)
        img = tmp_path / "frame.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        req = ImageToVideoRequest(image_path=str(img), motion_prompt="Pan", duration=5)
        result = gen.generate(req)

        assert result.status == GenerationStatus.FAILED
        assert "workflow" in result.error.lower()
        gm.submit_and_wait.assert_not_called()

    def test_generate_propagates_scene_and_project_id(self, tmp_path):
        from video_engine.models import ImageToVideoRequest
        gen, client, wm, gm, om = self._make_generator()

        img = tmp_path / "frame.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        req = ImageToVideoRequest(image_path=str(img), motion_prompt="Pan", duration=5)
        result = gen.generate(req, scene_id=2, project_id="proj_i2v")

        assert result.scene_id == 2
        assert result.project_id == "proj_i2v"


# ─────────────────────────────────────────────────────────────
# MultiSceneGenerator
# ─────────────────────────────────────────────────────────────

class TestMultiSceneGenerator:

    def _make_generator(self, t2v_results=None, i2v_results=None):
        from video_engine.multi_scene import MultiSceneGenerator

        t2v = MagicMock()
        if t2v_results is not None:
            t2v.generate.side_effect = t2v_results
        else:
            t2v.generate.return_value = _make_completed_result()

        i2v = MagicMock()
        if i2v_results is not None:
            i2v.generate.side_effect = i2v_results
        else:
            i2v.generate.return_value = _make_completed_result()

        return MultiSceneGenerator(t2v, i2v), t2v, i2v

    def _make_project(self, scenes):
        from video_engine.models import ProjectScenes
        return ProjectScenes(
            project_id="test_proj",
            scenes=scenes,
        )

    def test_all_t2v_scenes_completed(self):
        from video_engine.models import GenerationStatus
        gen, t2v, i2v = self._make_generator()
        project = self._make_project([
            {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
            {"scene_id": 2, "prompt": "Scene 2", "duration": 5},
        ])
        result = gen.generate(project)
        assert result.total_scenes == 2
        assert result.completed_scenes == 2
        assert result.failed_scenes == 0
        assert t2v.generate.call_count == 2
        i2v.generate.assert_not_called()

    def test_i2v_scene_routes_to_i2v_generator(self, tmp_path):
        img = tmp_path / "frame.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        gen, t2v, i2v = self._make_generator()
        project = self._make_project([
            {"scene_id": 1, "prompt": "T2V scene", "duration": 5},
            {"scene_id": 2, "prompt": "I2V scene", "duration": 5, "image_path": str(img)},
        ])
        result = gen.generate(project)
        assert t2v.generate.call_count == 1
        assert i2v.generate.call_count == 1

    def test_continues_after_one_scene_failure(self):
        from video_engine.models import GenerationStatus
        gen, t2v, i2v = self._make_generator(
            t2v_results=[
                _make_failed_result("scene 1 error"),
                _make_completed_result(scene_id=2),
            ]
        )
        project = self._make_project([
            {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
            {"scene_id": 2, "prompt": "Scene 2", "duration": 5},
        ])
        result = gen.generate(project)
        assert result.total_scenes == 2
        assert result.failed_scenes == 1
        assert result.completed_scenes == 1

    def test_continues_after_unexpected_exception(self):
        """An unexpected exception in a scene must not abort remaining scenes."""
        from video_engine.multi_scene import MultiSceneGenerator

        t2v = MagicMock()
        t2v.generate.side_effect = [
            RuntimeError("unexpected crash"),
            _make_completed_result(scene_id=2),
        ]
        i2v = MagicMock()

        gen = MultiSceneGenerator(t2v, i2v)
        project = self._make_project([
            {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
            {"scene_id": 2, "prompt": "Scene 2", "duration": 5},
        ])
        result = gen.generate(project)
        assert result.failed_scenes == 1
        assert result.completed_scenes == 1

    def test_scene_ids_stamped_on_results(self):
        from video_engine.multi_scene import MultiSceneGenerator
        from video_engine.models import GenerationResult, GenerationStatus

        t2v = MagicMock()
        t2v.generate.side_effect = [
            GenerationResult(
                status=GenerationStatus.COMPLETED,
                output_path="outputs/scene_005.mp4",
            ),
            GenerationResult(
                status=GenerationStatus.COMPLETED,
                output_path="outputs/scene_007.mp4",
            ),
        ]
        gen = MultiSceneGenerator(t2v, MagicMock())
        project = self._make_project([
            {"scene_id": 5, "prompt": "Scene 5", "duration": 5},
            {"scene_id": 7, "prompt": "Scene 7", "duration": 5},
        ])
        result = gen.generate(project)
        ids = [r.scene_id for r in result.results]
        assert 5 in ids
        assert 7 in ids

    def test_project_id_stamped_on_results(self):
        gen, t2v, i2v = self._make_generator()
        project = self._make_project([
            {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
        ])
        result = gen.generate(project)
        assert result.results[0].project_id == "test_proj"

    def test_summary_contains_output_paths(self):
        from video_engine.models import GenerationResult, GenerationStatus, VideoMetadata
        t2v = MagicMock()
        r = GenerationResult(
            status=GenerationStatus.COMPLETED,
            output_path="outputs/scene_001_abc.mp4",
        )
        t2v.generate.return_value = r

        from video_engine.multi_scene import MultiSceneGenerator
        gen = MultiSceneGenerator(t2v, MagicMock())
        project = self._make_project([
            {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
        ])
        multi = gen.generate(project)
        summary = multi.summary()
        assert "outputs/scene_001_abc.mp4" in summary["output_paths"]

    def test_all_failed_scenes_tracked(self):
        gen, t2v, i2v = self._make_generator(
            t2v_results=[
                _make_failed_result("err 1"),
                _make_failed_result("err 2"),
                _make_failed_result("err 3"),
            ]
        )
        project = self._make_project([
            {"scene_id": i, "prompt": f"Scene {i}", "duration": 5}
            for i in range(1, 4)
        ])
        result = gen.generate(project)
        assert result.failed_scenes == 3
        assert result.completed_scenes == 0
        assert result.has_failures is True
        assert result.all_completed is False


# ─────────────────────────────────────────────────────────────
# GenerationManager additional coverage
# ─────────────────────────────────────────────────────────────

class TestGenerationManagerAdditional:

    def test_submit_returns_failed_on_runtime_error(self):
        """Non-retryable RuntimeError must fail immediately without retrying."""
        from video_engine.generation_manager import GenerationManager
        from video_engine.models import GenerationStatus

        mock_client = MagicMock()
        mock_client.submit_prompt.side_effect = RuntimeError("node_errors found")

        gm = GenerationManager(mock_client, max_retries=3, poll_interval=0.01, timeout=10)
        result = gm.submit_and_wait(
            {"prompt": {"1": {}}, "client_id": "x"}, job_id="rt-error-job"
        )

        assert result.status == GenerationStatus.FAILED
        assert mock_client.submit_prompt.call_count == 1  # no retries

    def test_submit_returns_failed_when_no_output_files(self):
        from video_engine.generation_manager import GenerationManager
        from video_engine.models import GenerationStatus

        mock_client = MagicMock()
        mock_client.submit_prompt.return_value = "prompt-abc"
        mock_client.is_job_complete.return_value = True
        mock_client.get_history.return_value = {
            "outputs": {},
            "status": {"completed": True, "messages": []},
        }
        mock_client.get_output_files.return_value = []

        gm = GenerationManager(mock_client, max_retries=0, poll_interval=0.01, timeout=10)
        result = gm.submit_and_wait(
            {"prompt": {"1": {}}, "client_id": "x"}, job_id="no-files-job"
        )
        assert result.status == GenerationStatus.FAILED
        assert "no output files" in result.error.lower()

    def test_submit_attaches_output_files_on_success(self):
        from video_engine.generation_manager import GenerationManager
        from video_engine.models import GenerationStatus

        mock_client = MagicMock()
        mock_client.submit_prompt.return_value = "prompt-abc"
        mock_client.is_job_complete.return_value = True
        mock_client.get_history.return_value = {
            "outputs": {"5": {"videos": []}},
            "status": {"completed": True, "messages": []},
        }
        mock_client.get_output_files.return_value = [
            {"filename": "ComfyUI_00001_.mp4", "subfolder": "", "type": "output"}
        ]

        gm = GenerationManager(mock_client, max_retries=0, poll_interval=0.01, timeout=10)
        result = gm.submit_and_wait(
            {"prompt": {"1": {}}, "client_id": "x"}, job_id="success-job"
        )
        assert result.status == GenerationStatus.COMPLETED
        files = getattr(result, "_comfyui_output_files", [])
        assert len(files) == 1
        assert files[0]["filename"] == "ComfyUI_00001_.mp4"


# ─────────────────────────────────────────────────────────────
# ComfyUI connection additional coverage
# ─────────────────────────────────────────────────────────────

class TestComfyUIConnectionAdditional:

    def test_get_system_stats_raises_on_connect_error(self, mocker):
        import httpx
        from comfyui.connection import ComfyUIConnection

        mocker.patch("httpx.get", side_effect=httpx.ConnectError("refused"))
        conn = ComfyUIConnection()
        with pytest.raises(ConnectionError):
            conn.get_system_stats()

    def test_get_system_stats_raises_on_non_200(self, mocker):
        from comfyui.connection import ComfyUIConnection

        mock_resp = MagicMock()
        mock_resp.status_code = 503
        mock_resp.text = "Service unavailable"
        mocker.patch("httpx.get", return_value=mock_resp)

        conn = ComfyUIConnection()
        with pytest.raises(RuntimeError, match="503"):
            conn.get_system_stats()

    def test_get_system_stats_returns_dict_on_200(self, mocker):
        from comfyui.connection import ComfyUIConnection

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "system": {"os": "windows", "ram_total": 17179869184, "ram_free": 5368709120},
            "devices": [{"name": "NVIDIA RTX 3080", "type": "cuda", "vram_total": 10737418240}],
        }
        mocker.patch("httpx.get", return_value=mock_resp)

        conn = ComfyUIConnection()
        stats = conn.get_system_stats()
        assert "system" in stats
        assert "devices" in stats

    def test_get_gpu_info_returns_empty_when_unreachable(self, mocker):
        import httpx
        from comfyui.connection import ComfyUIConnection

        mocker.patch("httpx.get", side_effect=httpx.ConnectError("refused"))
        conn = ComfyUIConnection()
        gpu_info = conn.get_gpu_info()
        assert gpu_info == []

    def test_is_available_false_on_timeout(self, mocker):
        import httpx
        from comfyui.connection import ComfyUIConnection

        mocker.patch("httpx.get", side_effect=httpx.TimeoutException("timeout"))
        conn = ComfyUIConnection()
        assert conn.is_available() is False


# ─────────────────────────────────────────────────────────────
# model_config additional coverage
# ─────────────────────────────────────────────────────────────

class TestModelConfigAdditional:

    def test_both_models_have_apache_licence(self):
        from video_engine.model_config import ALL_MODELS
        for model in ALL_MODELS.values():
            assert "Apache" in model.licence, \
                f"{model.name} licence is not Apache 2.0: {model.licence}"

    def test_wan22_supports_both_modes(self):
        from video_engine.model_config import get_model
        m = get_model("wan22_ti2v_5b")
        assert m.supports_t2v is True
        assert m.supports_i2v is True

    def test_wan21_1b3_is_t2v_only(self):
        from video_engine.model_config import get_model
        m = get_model("wan21_t2v_1b3")
        assert m.supports_t2v is True
        assert m.supports_i2v is False

    def test_resolution_presets_exist(self):
        from video_engine.model_config import RESOLUTION_PRESETS
        assert "480p" in RESOLUTION_PRESETS
        assert "720p" in RESOLUTION_PRESETS
        assert RESOLUTION_PRESETS["480p"]["width"] == 832

    def test_validate_resolution_both_dimensions_over_limit(self):
        from video_engine.model_config import validate_resolution, get_model
        m = get_model("wan21_t2v_1b3")
        warnings = validate_resolution(1920, 1080, model=m)
        assert len(warnings) == 2

    def test_validate_resolution_one_dimension_over(self):
        from video_engine.model_config import validate_resolution, get_model
        m = get_model("wan21_t2v_1b3")
        warnings = validate_resolution(832, 1080, model=m)
        assert len(warnings) == 1
        assert "height" in warnings[0].lower()


# ─────────────────────────────────────────────────────────────
# VideoMetadata edge cases
# ─────────────────────────────────────────────────────────────

class TestVideoMetadataEdgeCases:

    def test_metadata_all_none_is_valid(self):
        from video_engine.models import VideoMetadata
        m = VideoMetadata()
        assert m.duration is None
        assert m.codec is None

    def test_metadata_all_fields_populated(self):
        from video_engine.models import VideoMetadata
        m = VideoMetadata(
            duration=5.0, width=832, height=480,
            fps=16.0, codec="h264", file_size=1234567, frame_count=80
        )
        assert m.duration == 5.0
        assert m.frame_count == 80

    def test_multi_scene_result_summary_format(self):
        from video_engine.models import MultiSceneResult, GenerationResult, GenerationStatus
        multi = MultiSceneResult(project_id="proj_x", total_scenes=2)
        multi.results.append(GenerationResult(
            status=GenerationStatus.COMPLETED,
            output_path="outputs/scene_001.mp4",
        ))
        multi.completed_scenes = 1

        summary = multi.summary()
        assert summary["project_id"] == "proj_x"
        assert summary["completed_scenes"] == 1
        assert "outputs/scene_001.mp4" in summary["output_paths"]

    def test_generation_result_to_dict_includes_all_keys(self):
        from video_engine.models import GenerationResult, GenerationStatus, VideoMetadata
        r = GenerationResult(
            status=GenerationStatus.COMPLETED,
            output_path="outputs/test.mp4",
            metadata=VideoMetadata(duration=5.0, width=832, height=480, fps=16.0),
            error=None,
        )
        d = r.to_dict()
        assert "job_id" in d
        assert "status" in d
        assert "output_path" in d
        assert "metadata" in d
        assert "error" in d
        assert d["error"] is None
