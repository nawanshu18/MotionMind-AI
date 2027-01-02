"""
tests/test_client.py
====================

Unit tests for the ComfyUI HTTP client layer (Phase 5).

All tests use pytest-mock to stub httpx — no running ComfyUI needed.

Markers
-------
unit        — mocked, no external dependencies
integration — requires a live ComfyUI instance (skipped by default)
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open


# ─────────────────────────────────────────────────────────────
# Import sanity
# ─────────────────────────────────────────────────────────────

def test_comfyui_client_importable():
    from comfyui.client import ComfyUIClient
    assert ComfyUIClient is not None


def test_comfyui_connection_importable():
    from comfyui.connection import ComfyUIConnection
    assert ComfyUIConnection is not None


def test_queue_manager_importable():
    from comfyui.queue_manager import QueueManager
    assert QueueManager is not None


def test_history_manager_importable():
    from comfyui.history import HistoryManager
    assert HistoryManager is not None


# ─────────────────────────────────────────────────────────────
# ComfyUIClient construction
# ─────────────────────────────────────────────────────────────

def test_client_accepts_custom_url():
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient(base_url="http://localhost:9999")
    assert client.base_url == "http://localhost:9999"


def test_client_strips_trailing_slash():
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient(base_url="http://127.0.0.1:8188/")
    assert not client.base_url.endswith("/")


def test_client_uses_settings_default_url():
    from comfyui.client import ComfyUIClient
    from video_engine.config import settings
    client = ComfyUIClient()
    assert settings.comfyui_base_url.rstrip("/") in client.base_url


# ─────────────────────────────────────────────────────────────
# ComfyUIClient.check_connection
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_check_connection_returns_true_on_200(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    mock_resp = MagicMock()
    mock_resp.status_code = 200

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.get.return_value = mock_resp
    client._http = mock_http

    assert client.check_connection() is True


@pytest.mark.unit
def test_check_connection_returns_false_on_connect_error(mocker):
    import httpx
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.get.side_effect = httpx.ConnectError("refused")
    client._http = mock_http

    assert client.check_connection() is False


@pytest.mark.unit
def test_check_connection_returns_false_on_non_200(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    mock_resp = MagicMock()
    mock_resp.status_code = 503

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.get.return_value = mock_resp
    client._http = mock_http

    assert client.check_connection() is False


# ─────────────────────────────────────────────────────────────
# ComfyUIClient.submit_prompt
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_submit_prompt_returns_prompt_id(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "prompt_id": "abc-123",
        "number": 1,
        "node_errors": {},
    }

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.post.return_value = mock_resp
    client._http = mock_http

    workflow = {"1": {"class_type": "KSampler", "inputs": {}}}
    prompt_id = client.submit_prompt(workflow, client_id="test-client")

    assert prompt_id == "abc-123"
    mock_http.post.assert_called_once()


@pytest.mark.unit
def test_submit_prompt_raises_on_connect_error(mocker):
    import httpx
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.post.side_effect = httpx.ConnectError("refused")
    client._http = mock_http

    with pytest.raises(ConnectionError):
        client.submit_prompt({"1": {}}, client_id="x")


@pytest.mark.unit
def test_submit_prompt_raises_on_empty_workflow():
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()
    with pytest.raises(ValueError, match="must not be empty"):
        client.submit_prompt({}, client_id="x")


@pytest.mark.unit
def test_submit_prompt_raises_on_node_errors(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "prompt_id": "abc-123",
        "number": 1,
        "node_errors": {"node_5": {"errors": ["missing input"]}},
    }

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.post.return_value = mock_resp
    client._http = mock_http

    with pytest.raises(RuntimeError, match="node errors"):
        client.submit_prompt({"1": {}}, client_id="x")


@pytest.mark.unit
def test_submit_prompt_raises_on_http_error(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.post.return_value = mock_resp
    client._http = mock_http

    with pytest.raises(RuntimeError, match="HTTP 500"):
        client.submit_prompt({"1": {}}, client_id="x")


# ─────────────────────────────────────────────────────────────
# ComfyUIClient.is_job_complete
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_is_job_complete_false_when_in_running(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    client.get_queue = MagicMock(return_value={
        "queue_running": [["0", "target-prompt-id", {}, {}, []]],
        "queue_pending": [],
    })

    assert client.is_job_complete("target-prompt-id") is False


@pytest.mark.unit
def test_is_job_complete_false_when_in_pending(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    client.get_queue = MagicMock(return_value={
        "queue_running": [],
        "queue_pending": [["1", "target-prompt-id", {}, {}, []]],
    })

    assert client.is_job_complete("target-prompt-id") is False


@pytest.mark.unit
def test_is_job_complete_true_when_not_in_queue(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    client.get_queue = MagicMock(return_value={
        "queue_running": [],
        "queue_pending": [],
    })

    assert client.is_job_complete("target-prompt-id") is True


# ─────────────────────────────────────────────────────────────
# ComfyUIClient.get_history
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_get_history_returns_entry_for_known_id(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    history_data = {
        "prompt-abc": {
            "outputs": {"5": {"videos": [{"filename": "out.mp4", "subfolder": "", "type": "output"}]}},
            "status": {"completed": True, "messages": []},
        }
    }
    client._get_json = MagicMock(return_value=history_data)

    entry = client.get_history("prompt-abc")
    assert "outputs" in entry


@pytest.mark.unit
def test_get_history_raises_key_error_for_unknown_id(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    client._get_json = MagicMock(return_value={"other-id": {}})

    with pytest.raises(KeyError):
        client.get_history("unknown-prompt-id")


# ─────────────────────────────────────────────────────────────
# ComfyUIClient.get_output_files
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_get_output_files_returns_video_list(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    client.get_history = MagicMock(return_value={
        "outputs": {
            "5": {
                "videos": [
                    {"filename": "ComfyUI_00001_.mp4", "subfolder": "", "type": "output"}
                ]
            }
        },
        "status": {"completed": True, "messages": []},
    })

    files = client.get_output_files("prompt-abc")
    assert len(files) == 1
    assert files[0]["filename"] == "ComfyUI_00001_.mp4"
    assert files[0]["type"] == "output"


@pytest.mark.unit
def test_get_output_files_returns_empty_on_key_error(mocker):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    client.get_history = MagicMock(side_effect=KeyError("not found"))

    files = client.get_output_files("missing-id")
    assert files == []


# ─────────────────────────────────────────────────────────────
# ComfyUIClient.upload_image
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_upload_image_raises_for_missing_file():
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    with pytest.raises(FileNotFoundError):
        client.upload_image(Path("definitely_does_not_exist.png"))


@pytest.mark.unit
def test_upload_image_returns_stored_name(mocker, tmp_path):
    from comfyui.client import ComfyUIClient
    client = ComfyUIClient()

    # Create a real temp file
    img = tmp_path / "test.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n")  # minimal PNG header bytes

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "name": "test_uploaded.png",
        "subfolder": "",
        "type": "input",
    }

    mock_http = MagicMock()
    mock_http.is_closed = False
    mock_http.post.return_value = mock_resp
    client._http = mock_http

    name = client.upload_image(img)
    assert name == "test_uploaded.png"


# ─────────────────────────────────────────────────────────────
# QueueManager
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_queue_manager_completes_immediately(mocker):
    from comfyui.queue_manager import QueueManager

    mock_client = MagicMock()
    mock_client.is_job_complete.return_value = True
    mock_client.get_history.return_value = {
        "outputs": {"5": {"videos": [{"filename": "out.mp4", "subfolder": "", "type": "output"}]}},
        "status": {"completed": True, "messages": []},
    }

    qm = QueueManager(mock_client, poll_interval=0.01, timeout=10)
    result = qm.wait_for_completion("prompt-xyz")

    assert "outputs" in result
    mock_client.is_job_complete.assert_called()


@pytest.mark.unit
def test_queue_manager_polls_until_done(mocker):
    import time
    from comfyui.queue_manager import QueueManager

    mock_client = MagicMock()
    # First two calls: still running. Third call: done.
    mock_client.is_job_complete.side_effect = [False, False, True]
    mock_client.get_history.return_value = {
        "outputs": {},
        "status": {"completed": True, "messages": []},
    }

    qm = QueueManager(mock_client, poll_interval=0.01, timeout=10)
    result = qm.wait_for_completion("prompt-xyz")

    assert mock_client.is_job_complete.call_count == 3


@pytest.mark.unit
def test_queue_manager_raises_timeout(mocker):
    from comfyui.queue_manager import QueueManager

    mock_client = MagicMock()
    mock_client.is_job_complete.return_value = False  # never completes

    qm = QueueManager(mock_client, poll_interval=0.01, timeout=0.05)

    with pytest.raises(TimeoutError, match="did not complete"):
        qm.wait_for_completion("prompt-xyz")


# ─────────────────────────────────────────────────────────────
# HistoryManager
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_history_manager_returns_videos(mocker):
    from comfyui.history import HistoryManager

    mock_client = MagicMock()
    mock_client.get_history.return_value = {
        "outputs": {
            "5": {"videos": [{"filename": "out.mp4", "subfolder": "", "type": "output"}]}
        },
        "status": {"completed": True, "messages": []},
    }

    hm = HistoryManager(mock_client)
    videos = hm.get_output_videos("prompt-abc")

    assert len(videos) == 1
    assert videos[0]["filename"] == "out.mp4"


@pytest.mark.unit
def test_history_manager_raises_on_job_error(mocker):
    from comfyui.history import HistoryManager

    mock_client = MagicMock()
    mock_client.get_history.return_value = {
        "outputs": {},
        "status": {
            "completed": False,
            "messages": [["execution_error", {"node_id": "5", "exception_message": "OOM"}]],
        },
    }

    hm = HistoryManager(mock_client)

    with pytest.raises(RuntimeError, match="errors"):
        hm.get_output_videos("prompt-abc")


@pytest.mark.unit
def test_history_manager_job_had_errors_false_on_success(mocker):
    from comfyui.history import HistoryManager

    mock_client = MagicMock()
    hm = HistoryManager(mock_client)

    entry = {
        "outputs": {},
        "status": {"completed": True, "messages": [["execution_start", {}], ["execution_success", {}]]},
    }
    assert hm.job_had_errors(entry) is False


@pytest.mark.unit
def test_history_manager_get_first_video_returns_none_when_empty(mocker):
    from comfyui.history import HistoryManager

    mock_client = MagicMock()
    mock_client.get_history.return_value = {
        "outputs": {"5": {"videos": []}},
        "status": {"completed": True, "messages": []},
    }

    hm = HistoryManager(mock_client)
    result = hm.get_first_video("prompt-abc")
    assert result is None


# ─────────────────────────────────────────────────────────────
# ComfyUIConnection
# ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_connection_is_available_true_on_200(mocker):
    import httpx
    from comfyui.connection import ComfyUIConnection

    mock_resp = MagicMock()
    mock_resp.status_code = 200

    mocker.patch("httpx.get", return_value=mock_resp)

    conn = ComfyUIConnection(base_url="http://127.0.0.1:8188")
    assert conn.is_available() is True


@pytest.mark.unit
def test_connection_is_available_false_on_connect_error(mocker):
    import httpx
    from comfyui.connection import ComfyUIConnection

    mocker.patch("httpx.get", side_effect=httpx.ConnectError("refused"))

    conn = ComfyUIConnection(base_url="http://127.0.0.1:8188")
    assert conn.is_available() is False


@pytest.mark.unit
def test_connection_get_available_models_empty_when_unreachable(mocker):
    from comfyui.connection import ComfyUIConnection

    conn = ComfyUIConnection(base_url="http://127.0.0.1:8188")
    conn.get_object_info = MagicMock(side_effect=ConnectionError("down"))

    models = conn.get_available_models()
    assert models == []


@pytest.mark.unit
def test_connection_get_available_models_parses_checkpoint_list(mocker):
    from comfyui.connection import ComfyUIConnection

    conn = ComfyUIConnection()
    conn.get_object_info = MagicMock(return_value={
        "CheckpointLoaderSimple": {
            "input": {
                "required": {
                    "ckpt_name": [["model_a.safetensors", "model_b.safetensors"]]
                }
            }
        }
    })

    models = conn.get_available_models()
    assert models == ["model_a.safetensors", "model_b.safetensors"]


# ─────────────────────────────────────────────────────────────
# Integration tests (skipped — require live ComfyUI)
# ─────────────────────────────────────────────────────────────

@pytest.mark.integration
def test_comfyui_is_reachable_live():
    """INTEGRATION: ComfyUI must respond at configured URL."""
    pytest.skip("Requires live ComfyUI instance. Run manually when ComfyUI is available.")


@pytest.mark.integration
def test_submit_and_poll_live():
    """INTEGRATION: Full submit + poll cycle against live ComfyUI."""
    pytest.skip("Requires live ComfyUI instance with a model loaded.")
