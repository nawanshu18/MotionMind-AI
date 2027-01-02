"""
Phase 1 verification script.

Run with: .\venv\Scripts\python.exe verify_phase1.py

Checks:
1. All video_engine modules import without error
2. All comfyui modules import without error
3. Pydantic models validate correctly
4. VideoEngine instantiates and returns status
5. NotImplementedError raised for future phases

Writes results to: phase1_report.txt
"""

import sys
import os
import traceback

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

results = []
passed = 0
failed = 0

def check(name, fn):
    global passed, failed
    try:
        fn()
        results.append(f"  PASS  {name}")
        passed += 1
    except Exception as e:
        results.append(f"  FAIL  {name}")
        results.append(f"        {type(e).__name__}: {e}")
        failed += 1

# ---- Import checks ----
check("Import video_engine.models", lambda: __import__("video_engine.models"))
check("Import video_engine.config", lambda: __import__("video_engine.config"))
check("Import video_engine.logger", lambda: __import__("video_engine.logger"))
check("Import video_engine.engine", lambda: __import__("video_engine.engine"))
check("Import video_engine.text_to_video", lambda: __import__("video_engine.text_to_video"))
check("Import video_engine.image_to_video", lambda: __import__("video_engine.image_to_video"))
check("Import video_engine.multi_scene", lambda: __import__("video_engine.multi_scene"))
check("Import video_engine.generation_manager", lambda: __import__("video_engine.generation_manager"))
check("Import video_engine.workflow_manager", lambda: __import__("video_engine.workflow_manager"))
check("Import video_engine.output_manager", lambda: __import__("video_engine.output_manager"))
check("Import comfyui.client", lambda: __import__("comfyui.client"))
check("Import comfyui.connection", lambda: __import__("comfyui.connection"))
check("Import comfyui.queue_manager", lambda: __import__("comfyui.queue_manager"))
check("Import comfyui.history", lambda: __import__("comfyui.history"))

# ---- VideoEngine instantiation ----
def check_engine_instantiation():
    from video_engine.engine import VideoEngine
    engine = VideoEngine()
    status = engine.get_engine_status()
    assert isinstance(status, dict)
    assert status["phase"] == 1
    assert "comfyui_url" in status

check("VideoEngine instantiates and returns status", check_engine_instantiation)

# ---- Model validation ----
def check_generation_request():
    from video_engine.models import GenerationRequest
    req = GenerationRequest(prompt="Mountain sunrise", duration=5.0, width=832, height=480, fps=16)
    assert req.prompt == "Mountain sunrise"
    assert req.width == 832

check("GenerationRequest validates valid input", check_generation_request)

def check_request_rejects_bad_width():
    from video_engine.models import GenerationRequest
    from pydantic import ValidationError
    try:
        GenerationRequest(prompt="Test", width=833)
        raise AssertionError("Should have raised ValidationError")
    except ValidationError:
        pass  # Expected

check("GenerationRequest rejects width not divisible by 8", check_request_rejects_bad_width)

def check_project_scenes():
    from video_engine.models import ProjectScenes
    p = ProjectScenes(
        project_id="demo_001",
        scenes=[
            {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
            {"scene_id": 2, "prompt": "Scene 2", "duration": 5},
        ]
    )
    assert len(p.scenes) == 2
    # Check default dimensions applied
    assert p.scenes[0].width == 832
    assert p.scenes[0].height == 480

check("ProjectScenes accepts valid scene data and applies defaults", check_project_scenes)

def check_duplicate_scene_ids():
    from video_engine.models import ProjectScenes
    from pydantic import ValidationError
    try:
        ProjectScenes(
            project_id="demo_001",
            scenes=[
                {"scene_id": 1, "prompt": "Scene 1", "duration": 5},
                {"scene_id": 1, "prompt": "Scene 2", "duration": 5},
            ]
        )
        raise AssertionError("Should have raised ValidationError")
    except ValidationError:
        pass  # Expected

check("ProjectScenes rejects duplicate scene IDs", check_duplicate_scene_ids)

def check_generation_result():
    from video_engine.models import GenerationResult, GenerationStatus
    r = GenerationResult(status=GenerationStatus.COMPLETED, output_path="outputs/test.mp4")
    assert r.is_successful()
    r2 = GenerationResult(status=GenerationStatus.FAILED, error="timeout")
    assert not r2.is_successful()

check("GenerationResult status logic works", check_generation_result)

# ---- NotImplementedError checks ----
def check_not_implemented_t2v():
    from video_engine.engine import VideoEngine
    engine = VideoEngine()
    try:
        engine.generate_video(prompt="Test")
        raise AssertionError("Should have raised NotImplementedError")
    except NotImplementedError:
        pass

check("generate_video raises NotImplementedError (Phase 8 pending)", check_not_implemented_t2v)

def check_not_implemented_multiscene():
    from video_engine.engine import VideoEngine
    engine = VideoEngine()
    try:
        engine.generate_multiple_scenes({"project_id": "x", "scenes": [{"scene_id": 1, "prompt": "T", "duration": 5}]})
        raise AssertionError("Should have raised NotImplementedError")
    except NotImplementedError:
        pass

check("generate_multiple_scenes raises NotImplementedError (Phase 10 pending)", check_not_implemented_multiscene)

# ---- Output filename check ----
def check_output_filename():
    import tempfile
    from pathlib import Path
    from video_engine.output_manager import OutputManager
    with tempfile.TemporaryDirectory() as tmpdir:
        om = OutputManager(comfyui_client=None, output_dir=Path(tmpdir))
        p = om.build_output_filename(job_id="abc12345-0000-0000-0000-000000000000", scene_id=3)
        assert "scene_003" in p.name
        assert p.suffix == ".mp4"

check("OutputManager.build_output_filename works", check_output_filename)

# ---- Write report ----
report_lines = [
    "=" * 60,
    "MotionMind AI Video Engine — Phase 1 Verification Report",
    "=" * 60,
    "",
    f"Python:  {sys.version}",
    "",
    "Results:",
] + results + [
    "",
    f"Passed: {passed}",
    f"Failed: {failed}",
    "",
    "Phase 1 status: " + ("COMPLETE" if failed == 0 else "ISSUES FOUND"),
    "=" * 60,
]

report = "\n".join(report_lines)
print(report)

with open("phase1_report.txt", "w", encoding="utf-8") as f:
    f.write(report)

print("\nReport saved to: phase1_report.txt")
sys.exit(0 if failed == 0 else 1)
