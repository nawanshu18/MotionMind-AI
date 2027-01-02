"""
tests/test_workflows.py
========================

Unit tests for WorkflowManager — Phase 6.

All tests run without ComfyUI. They verify workflow loading, validation,
parameter injection, frame calculation, and error handling.
"""

import json
import pytest
from pathlib import Path


# ─────────────────────────────────────────────────────────────
# Import sanity
# ─────────────────────────────────────────────────────────────

def test_workflow_manager_importable():
    from video_engine.workflow_manager import WorkflowManager
    assert WorkflowManager is not None


# ─────────────────────────────────────────────────────────────
# list_available_workflows
# ─────────────────────────────────────────────────────────────

def test_list_workflows_returns_empty_when_no_workflows(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager(workflow_dir=tmp_path)
    assert wm.list_available_workflows() == []


def test_list_workflows_finds_json_files(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    (tmp_path / "workflow_a.json").write_text("{}", encoding="utf-8")
    (tmp_path / "workflow_b.json").write_text("{}", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ignored", encoding="utf-8")

    wm = WorkflowManager(workflow_dir=tmp_path)
    found = wm.list_available_workflows()
    assert "workflow_a" in found
    assert "workflow_b" in found
    assert "notes" not in found


def test_real_workflow_files_are_present():
    """The actual workflow JSON files must exist in workflows/."""
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager()
    workflows = wm.list_available_workflows()
    assert "wan21_t2v_1b3_832x480" in workflows, \
        f"wan21_t2v_1b3_832x480 not found. Available: {workflows}"
    assert "wan21_i2v_480p_832x480" in workflows, \
        f"wan21_i2v_480p_832x480 not found. Available: {workflows}"
    assert "wan22_ti2v_5b_t2v_1280x704" in workflows
    assert "wan22_ti2v_5b_i2v_1280x704" in workflows


# ─────────────────────────────────────────────────────────────
# load_workflow
# ─────────────────────────────────────────────────────────────

def test_load_workflow_raises_for_missing_file(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager(workflow_dir=tmp_path)
    with pytest.raises(FileNotFoundError, match="not found"):
        wm.load_workflow("nonexistent_workflow")


def test_load_workflow_raises_for_invalid_json(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    (tmp_path / "bad.json").write_text("{ not json }", encoding="utf-8")
    wm = WorkflowManager(workflow_dir=tmp_path)
    with pytest.raises(ValueError, match="Invalid JSON"):
        wm.load_workflow("bad")


def test_load_real_t2v_workflow():
    """The T2V workflow file must load and contain expected node types."""
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager()
    wf = wm.load_workflow("wan21_t2v_1b3_832x480")

    assert isinstance(wf, dict)
    node_types = {v.get("class_type") for k, v in wf.items()
                  if k != "_metadata" and isinstance(v, dict)}
    assert "KSampler" in node_types
    assert "CLIPTextEncode" in node_types
    assert "UNETLoader" in node_types
    assert "VAEDecode" in node_types


def test_load_real_i2v_workflow():
    """The I2V workflow file must load and contain WanImageToVideo node."""
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager()
    wf = wm.load_workflow("wan21_i2v_480p_832x480")

    assert isinstance(wf, dict)
    node_types = {v.get("class_type") for k, v in wf.items()
                  if k != "_metadata" and isinstance(v, dict)}
    assert "WanImageToVideo" in node_types
    assert "LoadImage" in node_types
    assert "CLIPVisionLoader" in node_types


@pytest.mark.parametrize(
    "workflow_name,required_types",
    [
        (
            "wan22_ti2v_5b_t2v_1280x704",
            {"Wan22ImageToVideoLatent", "KSampler", "VHS_VideoCombine"},
        ),
        (
            "wan22_ti2v_5b_i2v_1280x704",
            {"Wan22ImageToVideoLatent", "LoadImage", "KSampler"},
        ),
    ],
)
def test_load_wan22_workflows_and_required_node_inputs(workflow_name, required_types):
    from video_engine.workflow_manager import WorkflowManager

    wm = WorkflowManager()
    workflow = wm.load_workflow(workflow_name)
    node_types = {
        node.get("class_type")
        for key, node in workflow.items()
        if key != "_metadata" and isinstance(node, dict)
    }

    assert required_types.issubset(node_types)
    assert wm.validate_workflow(workflow) == []


# ─────────────────────────────────────────────────────────────
# validate_workflow
# ─────────────────────────────────────────────────────────────

def test_validate_workflow_no_issues_on_real_t2v():
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager()
    wf = wm.load_workflow("wan21_t2v_1b3_832x480")
    issues = wm.validate_workflow(wf)
    assert issues == [], f"Unexpected validation issues: {issues}"


def test_validate_workflow_reports_missing_ksampler(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {}},
        "2": {"class_type": "VAEDecode", "inputs": {}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {}},
        "4": {"class_type": "VAELoader", "inputs": {}},
        "5": {"class_type": "VHS_VideoCombine", "inputs": {}},
    }
    (tmp_path / "test.json").write_text(json.dumps(wf), encoding="utf-8")
    wm = WorkflowManager(workflow_dir=tmp_path)
    wf_loaded = wm.load_workflow("test")
    issues = wm.validate_workflow(wf_loaded)
    assert any("KSampler" in i for i in issues)


def test_validate_empty_workflow_returns_issues(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    (tmp_path / "empty.json").write_text("{}", encoding="utf-8")
    wm = WorkflowManager(workflow_dir=tmp_path)
    wf = wm.load_workflow("empty")
    issues = wm.validate_workflow(wf)
    assert len(issues) > 0


def test_validate_workflow_reports_missing_and_invalid_required_inputs():
    from video_engine.workflow_manager import WorkflowManager

    wm = WorkflowManager()
    workflow = wm.load_workflow("wan22_ti2v_5b_i2v_1280x704")
    workflow["55"]["inputs"].pop("length")
    workflow["57"]["inputs"]["image"] = ""
    workflow["3"]["inputs"]["steps"] = "thirty"

    issues = wm.validate_workflow(workflow)
    assert any("length" in issue and "required" in issue for issue in issues)
    assert any("image" in issue and "non-empty string" in issue for issue in issues)
    assert any("steps" in issue and "integer" in issue for issue in issues)


def test_validate_wan22_i2v_requires_loadimage_and_connected_start_image():
    from video_engine.workflow_manager import WorkflowManager

    wm = WorkflowManager()
    workflow = wm.load_workflow("wan22_ti2v_5b_i2v_1280x704")
    workflow.pop("57")
    issues = wm.validate_workflow(workflow)
    assert any("requires a LoadImage node" in issue for issue in issues)
    assert any("start_image must connect to LoadImage" in issue for issue in issues)


def test_validate_wan22_latent_requires_vae_loader_connection():
    from video_engine.workflow_manager import WorkflowManager

    wm = WorkflowManager()
    workflow = wm.load_workflow("wan22_ti2v_5b_t2v_1280x704")
    workflow["55"]["inputs"]["vae"] = ["3", 0]
    issues = wm.validate_workflow(workflow)
    assert any("Node '55' input 'vae' must connect" in issue for issue in issues)


# ─────────────────────────────────────────────────────────────
# _duration_to_frames
# ─────────────────────────────────────────────────────────────

def test_duration_to_frames_5s_at_16fps():
    from video_engine.workflow_manager import WorkflowManager
    frames = WorkflowManager._duration_to_frames(5.0, 16)
    assert frames == 81   # 5 * 16 = 80, nearest odd >= 80 is 81


def test_duration_to_frames_is_always_odd():
    from video_engine.workflow_manager import WorkflowManager
    for duration in [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.5]:
        for fps in [16, 24]:
            frames = WorkflowManager._duration_to_frames(duration, fps)
            assert frames % 2 == 1, \
                f"Expected odd frames for duration={duration}, fps={fps}, got {frames}"


def test_duration_to_frames_minimum_9():
    from video_engine.workflow_manager import WorkflowManager
    frames = WorkflowManager._duration_to_frames(0.1, 16)
    assert frames >= 9


# ─────────────────────────────────────────────────────────────
# _resolve_seed
# ─────────────────────────────────────────────────────────────

def test_resolve_seed_fixed():
    from video_engine.workflow_manager import WorkflowManager
    assert WorkflowManager._resolve_seed(42) == 42
    assert WorkflowManager._resolve_seed(0) == 0


def test_resolve_seed_random_when_minus_one():
    from video_engine.workflow_manager import WorkflowManager
    seeds = {WorkflowManager._resolve_seed(-1) for _ in range(20)}
    assert len(seeds) > 1, "Random seed should vary across calls"


def test_resolve_seed_in_valid_range():
    from video_engine.workflow_manager import WorkflowManager
    for _ in range(50):
        s = WorkflowManager._resolve_seed(-1)
        assert 0 <= s < 2**32


# ─────────────────────────────────────────────────────────────
# build_text_to_video_payload
# ─────────────────────────────────────────────────────────────

def test_build_t2v_payload_injects_prompt():
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    req = GenerationRequest(
        prompt="Aerial mountain landscape at sunrise",
        duration=5.0, width=832, height=480, fps=16, seed=42
    )
    payload = wm.build_text_to_video_payload(req, client_id="test-client")

    workflow = payload["prompt"]
    # Node "6" is the positive prompt CLIPTextEncode
    assert workflow["6"]["inputs"]["text"] == "Aerial mountain landscape at sunrise"
    assert payload["client_id"] == "test-client"


def test_wan21_t2v_retains_16fps_and_frame_count():
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    workflow = WorkflowManager().build_text_to_video_payload(
        GenerationRequest(
            prompt="Wan 2.1 scene", duration=5, width=832, height=480, fps=24, seed=3
        ),
        client_id="wan21-t2v",
    )["prompt"]

    assert workflow["40"]["inputs"]["length"] == 81
    assert workflow["9"]["inputs"]["frame_rate"] == 16


def test_build_t2v_payload_injects_negative_prompt():
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    req = GenerationRequest(
        prompt="Mountain scene",
        negative_prompt="shaky camera",
        duration=5.0, width=832, height=480, fps=16, seed=1
    )
    payload = wm.build_text_to_video_payload(req, client_id="x")
    assert payload["prompt"]["7"]["inputs"]["text"] == "shaky camera"


def test_build_t2v_payload_uses_default_negative_when_none():
    from video_engine.workflow_manager import WorkflowManager, _WAN_DEFAULT_NEGATIVE
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    req = GenerationRequest(prompt="Sunset", duration=5, width=832, height=480, fps=16)
    payload = wm.build_t2v = wm.build_text_to_video_payload(req, client_id="x")
    neg = payload["prompt"]["7"]["inputs"]["text"]
    assert neg == _WAN_DEFAULT_NEGATIVE


def test_build_t2v_payload_injects_seed():
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16, seed=12345)
    payload = wm.build_text_to_video_payload(req, client_id="x")
    assert payload["prompt"]["3"]["inputs"]["seed"] == 12345


def test_build_t2v_payload_injects_dimensions():
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16, seed=1)
    payload = wm.build_text_to_video_payload(req, client_id="x")
    latent = payload["prompt"]["40"]["inputs"]
    assert latent["width"] == 832
    assert latent["height"] == 480


def test_build_t2v_payload_does_not_include_metadata():
    """The _metadata key must be stripped before submission."""
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    req = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
    payload = wm.build_text_to_video_payload(req, client_id="x")
    assert "_metadata" not in payload["prompt"]


def test_build_t2v_payload_does_not_mutate_original_workflow():
    """build_text_to_video_payload must deep-copy the workflow, not modify it."""
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    original = wm.load_workflow("wan21_t2v_1b3_832x480")
    original_prompt = original["6"]["inputs"]["text"]

    req = GenerationRequest(prompt="New prompt injected", duration=5, width=832, height=480, fps=16)
    wm.build_text_to_video_payload(req, client_id="x")

    # Reload and confirm original is unchanged
    reloaded = wm.load_workflow("wan21_t2v_1b3_832x480")
    assert reloaded["6"]["inputs"]["text"] == original_prompt


def test_wan22_t2v_injects_parameters_at_24fps():
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import GenerationRequest

    wm = WorkflowManager()
    request = GenerationRequest(
        prompt="Wan 2.2 scene",
        negative_prompt="avoid blur",
        duration=5,
        width=1152,
        height=640,
        fps=16,
        seed=2468,
    )
    payload = wm.build_text_to_video_payload(
        request,
        client_id="wan22-t2v",
        workflow_name="wan22_ti2v_5b_t2v_1280x704",
    )
    workflow = payload["prompt"]

    assert workflow["6"]["inputs"]["text"] == "Wan 2.2 scene"
    assert workflow["7"]["inputs"]["text"] == "avoid blur"
    assert workflow["55"]["inputs"]["width"] == 1152
    assert workflow["55"]["inputs"]["height"] == 640
    assert workflow["55"]["inputs"]["length"] == 121
    assert workflow["3"]["inputs"]["seed"] == 2468
    assert workflow["9"]["inputs"]["frame_rate"] == 24
    assert "_metadata" not in workflow


def test_wan22_i2v_injects_parameters_image_and_24fps(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import ImageToVideoRequest

    image = tmp_path / "source.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
    request = ImageToVideoRequest(
        image_path=str(image),
        motion_prompt="Wan 2.2 camera move",
        negative_prompt="avoid artifacts",
        duration=4,
        seed=8642,
    )
    payload = WorkflowManager().build_image_to_video_payload(
        request,
        uploaded_image_name="comfy_uploaded.png",
        client_id="wan22-i2v",
        workflow_name="wan22_ti2v_5b_i2v_1280x704",
    )
    workflow = payload["prompt"]

    assert workflow["6"]["inputs"]["text"] == "Wan 2.2 camera move"
    assert workflow["7"]["inputs"]["text"] == "avoid artifacts"
    assert workflow["55"]["inputs"]["width"] == 1280
    assert workflow["55"]["inputs"]["height"] == 704
    assert workflow["55"]["inputs"]["length"] == 97
    assert workflow["3"]["inputs"]["seed"] == 8642
    assert workflow["57"]["inputs"]["image"] == "comfy_uploaded.png"
    assert workflow["9"]["inputs"]["frame_rate"] == 24
    assert "_metadata" not in workflow


@pytest.mark.parametrize(
    "workflow_name,expected_unet,expected_vae,expected_clip",
    [
        (
            "wan22_ti2v_5b_t2v_1280x704",
            "wan2.2_ti2v_5B_fp16.safetensors",
            "wan2.2_vae.safetensors",
            "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
        ),
        (
            "wan22_ti2v_5b_i2v_1280x704",
            "wan2.2_ti2v_5B_fp16.safetensors",
            "wan2.2_vae.safetensors",
            "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
        ),
    ],
)
def test_wan22_workflow_model_component_filenames(
    workflow_name, expected_unet, expected_vae, expected_clip
):
    from video_engine.workflow_manager import WorkflowManager

    workflow = WorkflowManager().load_workflow(workflow_name)
    assert workflow["37"]["inputs"]["unet_name"] == expected_unet
    assert workflow["39"]["inputs"]["vae_name"] == expected_vae
    assert workflow["38"]["inputs"]["clip_name"] == expected_clip


# ─────────────────────────────────────────────────────────────
# build_image_to_video_payload
# ─────────────────────────────────────────────────────────────

def test_build_i2v_payload_injects_uploaded_image_name(tmp_path):
    """The uploaded ComfyUI image filename must appear in LoadImage node.
    The I2V workflow is specified explicitly because the active model (Wan 2.1
    T2V-1.3B) has no default I2V workflow.
    """
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import ImageToVideoRequest

    img = tmp_path / "test_frame.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    wm = WorkflowManager()
    req = ImageToVideoRequest(
        image_path=str(img),
        motion_prompt="Slow zoom into the frame",
        duration=5.0, seed=99
    )
    # Must specify workflow explicitly — active model has no I2V default
    payload = wm.build_image_to_video_payload(
        req,
        uploaded_image_name="uploaded_scene.png",
        client_id="test-i2v",
        workflow_name="wan21_i2v_480p_832x480",
    )
    # Node "52" is LoadImage
    assert payload["prompt"]["52"]["inputs"]["image"] == "uploaded_scene.png"


def test_wan21_i2v_stays_at_16fps(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import ImageToVideoRequest

    image = tmp_path / "source.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
    request = ImageToVideoRequest(
        image_path=str(image), motion_prompt="Pan slowly", duration=5, seed=7
    )
    workflow = WorkflowManager().build_image_to_video_payload(
        request,
        uploaded_image_name="wan21.png",
        client_id="wan21-i2v",
        workflow_name="wan21_i2v_480p_832x480",
    )["prompt"]

    assert workflow["50"]["inputs"]["length"] == 81
    assert workflow["9"]["inputs"]["frame_rate"] == 16


def test_build_i2v_payload_injects_motion_prompt(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import ImageToVideoRequest

    img = tmp_path / "frame.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    wm = WorkflowManager()
    req = ImageToVideoRequest(
        image_path=str(img),
        motion_prompt="Camera tracks left slowly",
        duration=4.0, seed=7
    )
    payload = wm.build_image_to_video_payload(
        req, "img.png", "client-x",
        workflow_name="wan21_i2v_480p_832x480",
    )
    assert payload["prompt"]["6"]["inputs"]["text"] == "Camera tracks left slowly"


def test_build_i2v_payload_strips_metadata(tmp_path):
    from video_engine.workflow_manager import WorkflowManager
    from video_engine.models import ImageToVideoRequest

    img = tmp_path / "frame.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    wm = WorkflowManager()
    req = ImageToVideoRequest(image_path=str(img), motion_prompt="Pan right", duration=5, seed=1)
    payload = wm.build_image_to_video_payload(
        req, "img.png", "x",
        workflow_name="wan21_i2v_480p_832x480",
    )
    assert "_metadata" not in payload["prompt"]


# ─────────────────────────────────────────────────────────────
# load_workflow raises on missing file (original test kept)
# ─────────────────────────────────────────────────────────────

def test_load_workflow_raises_not_implemented_is_gone():
    """WorkflowManager.load_workflow should NOT raise NotImplementedError anymore."""
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager()
    # Should raise FileNotFoundError for missing file, not NotImplementedError
    with pytest.raises(FileNotFoundError):
        wm.load_workflow("this_workflow_does_not_exist_xyz")
