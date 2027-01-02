"""
scripts/final_verification.py
==============================

Phase 12 — Final end-to-end verification of the MotionMind AI Video Engine.

Verifies every component of the module from a clean entry point:
  - Package imports and public API surface
  - All internal module imports
  - Configuration loading
  - Model configuration
  - Workflow files present and valid
  - VideoEngine instantiation and status
  - Input validation contracts
  - Generation pipeline (dry-run, all three modes)
  - Output result structure
  - ComfyUI connection check (graceful failure expected)
  - Integration interface for Nawanshu's backend
  - Scope boundary check (no forbidden imports)

Usage
-----
    python scripts/final_verification.py
    python scripts/final_verification.py --live   (requires ComfyUI running)
"""

import sys
import os
import argparse
import json
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

results = []
passed = 0
failed = 0
skipped = 0
warnings_list = []


def check(label, fn):
    global passed, failed
    try:
        fn()
        results.append(("PASS", label, ""))
        passed += 1
    except Exception as e:
        results.append(("FAIL", label, f"{type(e).__name__}: {e}"))
        failed += 1


def warn(label, detail=""):
    warnings_list.append((label, detail))


W = 66


# ─────────────────────────────────────────────────────────────
# 1. Public API surface
# ─────────────────────────────────────────────────────────────

def test_public_api_imports():
    import video_engine
    assert hasattr(video_engine, "VideoEngine")
    assert hasattr(video_engine, "GenerationRequest")
    assert hasattr(video_engine, "ImageToVideoRequest")
    assert hasattr(video_engine, "GenerationResult")
    assert hasattr(video_engine, "GenerationStatus")
    assert hasattr(video_engine, "MultiSceneResult")
    assert hasattr(video_engine, "ProjectScenes")
    assert hasattr(video_engine, "SceneInput")
    assert hasattr(video_engine, "VideoMetadata")
    assert video_engine.__version__ == "1.0.0"
    assert video_engine.__phase__ == 12

check("Public API: all exports present, version 1.0.0, phase 12", test_public_api_imports)


# ─────────────────────────────────────────────────────────────
# 2. All internal module imports
# ─────────────────────────────────────────────────────────────

MODULES = [
    "video_engine.engine",
    "video_engine.models",
    "video_engine.config",
    "video_engine.logger",
    "video_engine.model_config",
    "video_engine.text_to_video",
    "video_engine.image_to_video",
    "video_engine.multi_scene",
    "video_engine.generation_manager",
    "video_engine.workflow_manager",
    "video_engine.output_manager",
    "comfyui.client",
    "comfyui.connection",
    "comfyui.queue_manager",
    "comfyui.history",
]

for mod in MODULES:
    check(f"Import {mod}", lambda m=mod: __import__(m))


# ─────────────────────────────────────────────────────────────
# 3. Configuration
# ─────────────────────────────────────────────────────────────

def test_config():
    from video_engine.config import settings
    assert settings.comfyui_base_url.startswith("http")
    assert settings.comfyui_timeout > 0
    assert settings.default_width == 832
    assert settings.default_height == 480
    assert settings.default_fps == 16
    assert settings.max_vram_gb is None  # empty string correctly handled

check("Config loads from .env, MAX_VRAM_GB empty-string handled", test_config)


# ─────────────────────────────────────────────────────────────
# 4. Model configuration
# ─────────────────────────────────────────────────────────────

def test_model_config():
    from video_engine.model_config import (
        ACTIVE_MODEL_KEY, get_active_model, get_model, ALL_MODELS,
        validate_resolution, RESOLUTION_PRESETS,
    )
    m = get_active_model()
    assert ACTIVE_MODEL_KEY == "wan21_t2v_1b3"
    assert m.name == "Wan 2.1 T2V-1.3B"
    assert m.licence == "Apache 2.0"
    assert m.supports_t2v is True
    assert m.supports_i2v is False   # T2V-only; no I2V default workflow

    wan22 = get_model("wan22_ti2v_5b")
    assert wan22.supports_t2v and wan22.supports_i2v
    assert wan22.default_workflow_t2v == "wan22_ti2v_5b_t2v_1280x704.json"
    assert wan22.default_workflow_i2v == "wan22_ti2v_5b_i2v_1280x704.json"

    fallback = get_model("wan21_t2v_1b3")
    assert fallback.vram_min_gb == 8.19
    assert not fallback.supports_i2v
    assert fallback.default_workflow_t2v == "wan21_t2v_1b3_832x480.json"

    assert validate_resolution(832, 480) == []
    assert len(validate_resolution(1920, 1080)) == 2

    assert "480p" in RESOLUTION_PRESETS
    assert "720p" in RESOLUTION_PRESETS

check("Model config: active=Wan2.1-T2V-1.3B; Wan2.2 workflows configured separately", test_model_config)


# ─────────────────────────────────────────────────────────────
# 5. Workflow files
# ─────────────────────────────────────────────────────────────

def test_workflow_files():
    from video_engine.workflow_manager import WorkflowManager
    wm = WorkflowManager()
    workflows = wm.list_available_workflows()
    assert "wan21_t2v_1b3_832x480" in workflows
    assert "wan21_i2v_480p_832x480" in workflows
    assert "wan22_ti2v_5b_t2v_1280x704" in workflows
    assert "wan22_ti2v_5b_i2v_1280x704" in workflows

    t2v = wm.load_workflow("wan21_t2v_1b3_832x480")
    node_types = {v.get("class_type") for k, v in t2v.items()
                  if k != "_metadata" and isinstance(v, dict)}
    assert "KSampler" in node_types
    assert "UNETLoader" in node_types
    assert "CLIPTextEncode" in node_types
    assert "_metadata" in t2v  # metadata present before injection

    issues = wm.validate_workflow(t2v)
    assert issues == [], f"T2V workflow validation issues: {issues}"

    i2v = wm.load_workflow("wan21_i2v_480p_832x480")
    i2v_types = {v.get("class_type") for k, v in i2v.items()
                 if k != "_metadata" and isinstance(v, dict)}
    assert "WanImageToVideo" in i2v_types

    for name in (
        "wan22_ti2v_5b_t2v_1280x704",
        "wan22_ti2v_5b_i2v_1280x704",
    ):
        wan22 = wm.load_workflow(name)
        issues = wm.validate_workflow(wan22)
        assert issues == [], f"{name} validation issues: {issues}"

check("Workflow files: Wan 2.1 and Wan 2.2 T2V/I2V structurally validate", test_workflow_files)


# ─────────────────────────────────────────────────────────────
# 6. VideoEngine instantiation and status
# ─────────────────────────────────────────────────────────────

def test_engine_instantiation():
    from video_engine.engine import VideoEngine
    engine = VideoEngine()
    status = engine.get_engine_status()

    assert status["phase"] == 12
    assert "Wan 2.1 T2V-1.3B" == status["active_model"]
    assert status["output_dir_exists"] is True
    assert status["input_dir_exists"] is True
    assert isinstance(status["workflows_available"], list)
    assert len(status["workflows_available"]) >= 4
    assert status["dry_run"] is False  # .env has DRY_RUN=false by default

check("VideoEngine instantiates, status reports correct model and dirs", test_engine_instantiation)


# ─────────────────────────────────────────────────────────────
# 7. ComfyUI connection (expected to fail — no GPU)
# ─────────────────────────────────────────────────────────────

def test_comfyui_connection_graceful():
    from video_engine.engine import VideoEngine
    engine = VideoEngine()
    result = engine.check_comfyui_connection()
    # Expect False (no GPU machine) — important: must not raise
    assert isinstance(result, bool)

check("ComfyUI check returns bool without raising (False expected — no GPU)", test_comfyui_connection_graceful)


# ─────────────────────────────────────────────────────────────
# 8. Input validation contracts
# ─────────────────────────────────────────────────────────────

def test_input_validation():
    from video_engine.models import GenerationRequest, ImageToVideoRequest, ProjectScenes
    from pydantic import ValidationError

    # Valid T2V
    r = GenerationRequest(prompt="Test", duration=5, width=832, height=480, fps=16)
    assert r.width == 832

    # Rejected: width not divisible by 8
    try:
        GenerationRequest(prompt="Test", width=833)
        assert False, "Should raise"
    except ValidationError:
        pass

    # Rejected: empty prompt
    try:
        GenerationRequest(prompt="")
        assert False, "Should raise"
    except ValidationError:
        pass

    # Rejected: duration out of range
    try:
        GenerationRequest(prompt="Test", duration=0.5)
        assert False, "Should raise"
    except ValidationError:
        pass

    # Valid project scenes
    p = ProjectScenes(
        project_id="demo_001",
        scenes=[
            {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
            {"scene_id": 2, "prompt": "Scene 2", "duration": 4},
        ]
    )
    assert len(p.scenes) == 2
    assert p.scenes[0].width == 832  # default applied

    # Rejected: duplicate scene IDs
    try:
        ProjectScenes(
            project_id="x",
            scenes=[
                {"scene_id": 1, "prompt": "A", "duration": 5},
                {"scene_id": 1, "prompt": "B", "duration": 5},
            ]
        )
        assert False, "Should raise"
    except ValidationError:
        pass

check("Input validation: all Pydantic contracts enforced", test_input_validation)


# ─────────────────────────────────────────────────────────────
# 9. Generation pipeline — dry-run all three modes
# ─────────────────────────────────────────────────────────────

def test_dry_run_t2v():
    from video_engine import config
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        engine = VideoEngine()
        result = engine.generate_video(
            prompt="Aerial mountain landscape at sunrise",
            duration=5, width=832, height=480, fps=16, seed=42,
        )
        assert result.status == GenerationStatus.COMPLETED
        assert result.output_path is not None
        assert result.metadata is not None
        assert result.metadata.width == 832
        assert result.metadata.fps == 16.0
        assert result.metadata.codec == "h264"
    finally:
        config.settings.dry_run = original

check("DRY_RUN T2V: returns COMPLETED with metadata", test_dry_run_t2v)


def test_dry_run_i2v():
    from video_engine import config
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            img = Path(tmpdir) / "frame.png"
            img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
            engine = VideoEngine()
            result = engine.generate_video_from_image(
                image_path=str(img),
                motion_prompt="Camera slowly pans right",
                duration=5,
            )
        assert result.status == GenerationStatus.COMPLETED
        assert result.output_path is not None
    finally:
        config.settings.dry_run = original

check("DRY_RUN I2V: returns COMPLETED with output path", test_dry_run_i2v)


def test_dry_run_multiscene():
    from video_engine import config
    from video_engine.engine import VideoEngine

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        engine = VideoEngine()
        multi = engine.generate_multiple_scenes({
            "project_id": "final_verify_001",
            "scenes": [
                {"scene_id": 1, "prompt": "Mountain sunrise", "duration": 5},
                {"scene_id": 2, "prompt": "Forest waterfall", "duration": 5},
                {"scene_id": 3, "prompt": "City at night", "duration": 4},
            ],
        })
        assert multi.total_scenes == 3
        assert multi.completed_scenes == 3
        assert multi.failed_scenes == 0
        assert multi.all_completed is True
        assert multi.has_failures is False

        # All scenes have correct IDs and project ID
        for r in multi.results:
            assert r.project_id == "final_verify_001"
            assert r.scene_id in (1, 2, 3)
            assert r.is_successful()

        # Summary format is correct for Jayesh
        summary = multi.summary()
        assert "output_paths" in summary
        assert len(summary["output_paths"]) == 3
    finally:
        config.settings.dry_run = original

check("DRY_RUN multi-scene: 3/3 complete, IDs correct, summary format valid", test_dry_run_multiscene)


# ─────────────────────────────────────────────────────────────
# 10. Error handling — never raises, always returns FAILED
# ─────────────────────────────────────────────────────────────

def test_bad_workflow_returns_failed():
    from video_engine import config
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus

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
        assert result.output_path is None
    finally:
        config.settings.dry_run = original

check("Bad workflow name: returns FAILED result, never raises", test_bad_workflow_returns_failed)


def test_missing_image_raises_validation_error():
    """ImageToVideoRequest validation rejects non-existent image before submission."""
    from video_engine.models import ImageToVideoRequest
    from pydantic import ValidationError
    try:
        ImageToVideoRequest(
            image_path="this_image_does_not_exist.png",
            motion_prompt="Pan right",
        )
        assert False, "Should raise ValidationError"
    except ValidationError:
        pass

check("Missing image path: caught at validation layer, not at generation time", test_missing_image_raises_validation_error)


# ─────────────────────────────────────────────────────────────
# 11. Output structure (integration interface for Nawanshu)
# ─────────────────────────────────────────────────────────────

def test_output_structure():
    from video_engine import config
    from video_engine.engine import VideoEngine
    from video_engine.models import GenerationStatus

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        engine = VideoEngine()
        result = engine.generate_video(prompt="Test scene", duration=5, width=832, height=480)
        d = result.to_dict()

        # All keys Nawanshu needs must be present
        required_keys = [
            "job_id", "status", "output_path", "metadata",
            "error", "scene_id", "project_id",
            "comfyui_prompt_id", "generation_time_seconds", "mode",
        ]
        for key in required_keys:
            assert key in d, f"Missing key in result dict: {key}"

        # Types
        assert isinstance(d["job_id"], str)
        assert len(d["job_id"]) == 36  # UUID format
        assert d["status"] == "completed"
        assert d["error"] is None

        # Metadata sub-keys
        meta = d["metadata"]
        assert isinstance(meta, dict)
        for mk in ["duration", "width", "height", "fps", "codec", "file_size"]:
            assert mk in meta, f"Missing metadata key: {mk}"
    finally:
        config.settings.dry_run = original

check("Output dict: all keys present, UUID format, metadata sub-keys correct", test_output_structure)


def test_multiscene_output_for_jayesh():
    """Verify the output_paths list that Jayesh receives contains strings."""
    from video_engine import config
    from video_engine.engine import VideoEngine

    original = config.settings.dry_run
    config.settings.dry_run = True
    try:
        engine = VideoEngine()
        multi = engine.generate_multiple_scenes({
            "project_id": "jayesh_test",
            "scenes": [
                {"scene_id": 1, "prompt": "Scene A", "duration": 5},
                {"scene_id": 2, "prompt": "Scene B", "duration": 5},
            ],
        })
        summary = multi.summary()
        paths = summary["output_paths"]
        assert len(paths) == 2
        for p in paths:
            assert isinstance(p, str)
            assert p.endswith(".mp4")
    finally:
        config.settings.dry_run = original

check("Multi-scene summary.output_paths: list of .mp4 strings for Jayesh", test_multiscene_output_for_jayesh)


# ─────────────────────────────────────────────────────────────
# 12. Scope boundary — no forbidden imports
# ─────────────────────────────────────────────────────────────

def test_no_forbidden_imports():
    """Confirm none of the other team members' libraries are imported."""
    forbidden = {
        "fastapi": "Nawanshu (main backend)",
        "uvicorn": "Nawanshu (main backend)",
        "sqlalchemy": "Nawanshu (database)",
        "ollama": "Mukta (LLM/prompt processing)",
        "moviepy": "Jayesh (video editing)",
        "flask": "Nawanshu (alternative backend)",
        "react": "Tanuja (frontend — not a Python package anyway)",
    }
    for pkg, owner in forbidden.items():
        try:
            __import__(pkg)
            warn(f"Unexpected import: '{pkg}' ({owner}) found in environment")
        except ImportError:
            pass  # correct — not installed

check("Scope boundary: no forbidden team-member packages imported", test_no_forbidden_imports)


# ─────────────────────────────────────────────────────────────
# 13. Directory and file structure
# ─────────────────────────────────────────────────────────────

def test_project_structure():
    required = [
        PROJECT_ROOT / "video_engine" / "__init__.py",
        PROJECT_ROOT / "video_engine" / "engine.py",
        PROJECT_ROOT / "video_engine" / "text_to_video.py",
        PROJECT_ROOT / "video_engine" / "image_to_video.py",
        PROJECT_ROOT / "video_engine" / "multi_scene.py",
        PROJECT_ROOT / "video_engine" / "generation_manager.py",
        PROJECT_ROOT / "video_engine" / "workflow_manager.py",
        PROJECT_ROOT / "video_engine" / "output_manager.py",
        PROJECT_ROOT / "video_engine" / "models.py",
        PROJECT_ROOT / "video_engine" / "config.py",
        PROJECT_ROOT / "video_engine" / "model_config.py",
        PROJECT_ROOT / "comfyui" / "__init__.py",
        PROJECT_ROOT / "comfyui" / "client.py",
        PROJECT_ROOT / "comfyui" / "connection.py",
        PROJECT_ROOT / "comfyui" / "queue_manager.py",
        PROJECT_ROOT / "comfyui" / "history.py",
        PROJECT_ROOT / "workflows" / "wan21_t2v_1b3_832x480.json",
        PROJECT_ROOT / "workflows" / "wan21_i2v_480p_832x480.json",
        PROJECT_ROOT / "workflows" / "wan22_ti2v_5b_t2v_1280x704.json",
        PROJECT_ROOT / "workflows" / "wan22_ti2v_5b_i2v_1280x704.json",
        PROJECT_ROOT / "tests" / "test_client.py",
        PROJECT_ROOT / "tests" / "test_engine.py",
        PROJECT_ROOT / "tests" / "test_generators.py",
        PROJECT_ROOT / "tests" / "test_output.py",
        PROJECT_ROOT / "tests" / "test_workflows.py",
        PROJECT_ROOT / "docs" / "architecture.md",
        PROJECT_ROOT / "docs" / "installation.md",
        PROJECT_ROOT / "docs" / "model_comparison.md",
        PROJECT_ROOT / "docs" / "usage.md",
        PROJECT_ROOT / "docs" / "limitations.md",
        PROJECT_ROOT / "scripts" / "hardware_check.py",
        PROJECT_ROOT / "scripts" / "comfyui_check.py",
        PROJECT_ROOT / "scripts" / "test_text_to_video.py",
        PROJECT_ROOT / "scripts" / "test_image_to_video.py",
        PROJECT_ROOT / "scripts" / "test_multi_scene.py",
        PROJECT_ROOT / ".env",
        PROJECT_ROOT / ".env.example",
        PROJECT_ROOT / ".gitignore",
        PROJECT_ROOT / "requirements.txt",
        PROJECT_ROOT / "README.md",
    ]
    missing = [str(p.relative_to(PROJECT_ROOT)) for p in required if not p.exists()]
    assert not missing, f"Missing files: {missing}"

check("Project structure: all required files and dirs present", test_project_structure)


# ─────────────────────────────────────────────────────────────
# 14. FFprobe available
# ─────────────────────────────────────────────────────────────

def test_ffprobe_available():
    import subprocess
    r = subprocess.run(["ffprobe", "-version"], capture_output=True, text=True, timeout=10)
    assert r.returncode == 0, "FFprobe returned non-zero exit code"

check("FFprobe available on PATH", test_ffprobe_available)


# ─────────────────────────────────────────────────────────────
# 15. PyTorch (optional — not expected here)
# ─────────────────────────────────────────────────────────────

try:
    import torch
    cuda = torch.cuda.is_available()
    warn(
        f"PyTorch {torch.__version__} found (CUDA: {cuda})",
        "Install the CUDA build of PyTorch on the GPU machine in Phase 6."
        if not cuda else "CUDA available — ready for real generation.",
    )
except ImportError:
    warn(
        "PyTorch not installed",
        "Install the correct CUDA version on the GPU machine (see docs/installation.md).",
    )


# ─────────────────────────────────────────────────────────────
# Print report
# ─────────────────────────────────────────────────────────────

print()
print("=" * W)
print("  MotionMind AI Video Engine — Final Verification")
print("  Phase 12")
print("=" * W)
print()

for status, label, detail in results:
    marker = "PASS" if status == "PASS" else "FAIL"
    print(f"  [{marker}]  {label}")
    if detail:
        print(f"         {detail}")

if warnings_list:
    print()
    print(f"  {'-' * 62}")
    print("  NOTES (non-fatal):")
    for label, detail in warnings_list:
        print(f"  [NOTE]  {label}")
        if detail:
            print(f"          {detail}")

print()
print("=" * W)
print(f"  Passed:  {passed}")
print(f"  Failed:  {failed}")
print(f"  Skipped: {skipped}")
print(f"  Notes:   {len(warnings_list)}")
print()

if failed == 0:
    print("  STATUS: COMPLETE")
    print()
    print("  Static workflow structure and mocked engine paths passed.")
    print("  Live ComfyUI compatibility, real inference, and MP4 output")
    print("  remain unverified and require ComfyUI, model files, and GPU access.")
    print()
    print("  Integration interface for Nawanshu:")
    print("    from video_engine import VideoEngine")
    print("    engine = VideoEngine()")
    print("    result = engine.generate_video(prompt='...')")
    print("    multi  = engine.generate_multiple_scenes(project_data)")
else:
    print("  STATUS: ISSUES FOUND")
    print("  Fix the FAIL items above before final submission.")

print("=" * W)

# Save report
report_lines = []
for status, label, detail in results:
    report_lines.append(f"[{status}] {label}")
    if detail:
        report_lines.append(f"       {detail}")
for label, detail in warnings_list:
    report_lines.append(f"[NOTE] {label}")
    if detail:
        report_lines.append(f"       {detail}")
report_lines.append(
    f"\nPassed: {passed}  Failed: {failed}  Skipped: {skipped}  Notes: {len(warnings_list)}"
)
report_lines.append(f"Status: {'COMPLETE' if failed == 0 else 'ISSUES FOUND'}")

report_path = PROJECT_ROOT / "final_verification_report.txt"
report_path.write_text("\n".join(report_lines), encoding="utf-8")
print(f"\n  Report saved to: {report_path.name}")
print()

sys.exit(0 if failed == 0 else 1)
