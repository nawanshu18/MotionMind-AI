"""
scripts/verify_environment.py
==============================

Phase 4 — Full Python environment verification.

Checks every dependency, import, configuration value, and directory
that the engine needs. Produces a pass/fail report and exits with
code 0 (all pass) or 1 (any failures).

Usage
-----
    python scripts/verify_environment.py
"""

import sys
import os
from pathlib import Path

# Project root is one level above scripts/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

results = []
passed = 0
failed = 0
warnings = []


def ok(label):
    global passed
    results.append(("PASS", label, ""))
    passed += 1


def fail(label, detail=""):
    global failed
    results.append(("FAIL", label, detail))
    failed += 1


def warn(label, detail=""):
    warnings.append((label, detail))


# ─────────────────────────────────────────────
# 1. Python version
# ─────────────────────────────────────────────
major, minor = sys.version_info.major, sys.version_info.minor
if major == 3 and minor >= 10:
    ok(f"Python version ({major}.{minor}.{sys.version_info.micro})")
else:
    fail(f"Python version", f"Need 3.10+, found {major}.{minor}")


# ─────────────────────────────────────────────
# 2. Required third-party packages
# ─────────────────────────────────────────────
REQUIRED_PACKAGES = [
    ("httpx",            "0.29.0"),
    ("pydantic",         "2.14.4"),
    ("pydantic_settings","2.17.0"),
    ("dotenv",           None),       # python-dotenv, imports as dotenv
    ("pytest",           "9.2.0"),
    ("pytest_mock",      "3.14.0"),
    ("psutil",           "7.2.2"),
    ("anyio",            "4.17.0"),
    ("rich",             "15.0.0"),
]

for pkg, expected_ver in REQUIRED_PACKAGES:
    try:
        mod = __import__(pkg)
        ver = getattr(mod, "__version__", "unknown")
        if expected_ver and ver != expected_ver:
            warn(f"{pkg} version mismatch", f"expected {expected_ver}, got {ver}")
        ok(f"Import {pkg} ({ver})")
    except ImportError as e:
        fail(f"Import {pkg}", str(e))


# ─────────────────────────────────────────────
# 3. Standard library modules used by the engine
# ─────────────────────────────────────────────
STDLIB = ["uuid", "json", "pathlib", "subprocess", "logging",
          "enum", "dataclasses", "typing", "os", "sys", "time"]
for mod in STDLIB:
    try:
        __import__(mod)
        ok(f"stdlib: {mod}")
    except ImportError as e:
        fail(f"stdlib: {mod}", str(e))


# ─────────────────────────────────────────────
# 4. All video_engine modules
# ─────────────────────────────────────────────
ENGINE_MODULES = [
    "video_engine.models",
    "video_engine.config",
    "video_engine.logger",
    "video_engine.engine",
    "video_engine.model_config",
    "video_engine.text_to_video",
    "video_engine.image_to_video",
    "video_engine.multi_scene",
    "video_engine.generation_manager",
    "video_engine.workflow_manager",
    "video_engine.output_manager",
]

for mod in ENGINE_MODULES:
    try:
        __import__(mod)
        ok(f"Import {mod}")
    except Exception as e:
        fail(f"Import {mod}", str(e))


# ─────────────────────────────────────────────
# 5. All comfyui modules
# ─────────────────────────────────────────────
COMFYUI_MODULES = [
    "comfyui.client",
    "comfyui.connection",
    "comfyui.queue_manager",
    "comfyui.history",
]

for mod in COMFYUI_MODULES:
    try:
        __import__(mod)
        ok(f"Import {mod}")
    except Exception as e:
        fail(f"Import {mod}", str(e))


# ─────────────────────────────────────────────
# 6. VideoEngine instantiation and status
# ─────────────────────────────────────────────
try:
    from video_engine.engine import VideoEngine
    engine = VideoEngine()
    status = engine.get_engine_status()
    assert isinstance(status, dict)
    assert status["phase"] == 1
    ok("VideoEngine instantiates cleanly")
except Exception as e:
    fail("VideoEngine instantiation", str(e))


# ─────────────────────────────────────────────
# 7. Pydantic model validation contracts
# ─────────────────────────────────────────────
try:
    from video_engine.models import GenerationRequest, ProjectScenes, GenerationResult, GenerationStatus
    from pydantic import ValidationError

    # Valid request
    r = GenerationRequest(prompt="Aerial mountain sunrise", duration=5, width=832, height=480, fps=16)
    assert r.width == 832

    # Invalid width
    try:
        GenerationRequest(prompt="Test", width=833)
        fail("Pydantic rejects width=833", "No error raised")
    except ValidationError:
        ok("Pydantic rejects width not divisible by 8")

    # Valid project scenes
    p = ProjectScenes(
        project_id="test_001",
        scenes=[
            {"scene_id": 1, "prompt": "Scene one", "duration": 5},
            {"scene_id": 2, "prompt": "Scene two", "duration": 4},
        ]
    )
    assert len(p.scenes) == 2
    assert p.scenes[0].width == 832   # default applied
    ok("ProjectScenes validates and applies defaults")

    # GenerationResult status
    r_ok = GenerationResult(status=GenerationStatus.COMPLETED, output_path="outputs/x.mp4")
    assert r_ok.is_successful()
    r_fail = GenerationResult(status=GenerationStatus.FAILED, error="timeout")
    assert not r_fail.is_successful()
    ok("GenerationResult status logic correct")

except Exception as e:
    fail("Pydantic model validation", str(e))


# ─────────────────────────────────────────────
# 8. Model config (Phase 3 output)
# ─────────────────────────────────────────────
try:
    from video_engine.model_config import get_active_model, validate_resolution
    m = get_active_model()
    assert m.name == "Wan 2.2 TI2V-5B"
    assert m.licence == "Apache 2.0"
    w = validate_resolution(832, 480)
    assert w == []
    ok("model_config: active model Wan 2.2 TI2V-5B, 832x480 valid")
except Exception as e:
    fail("model_config", str(e))


# ─────────────────────────────────────────────
# 9. Settings / .env loading
# ─────────────────────────────────────────────
try:
    from video_engine.config import settings
    assert settings.comfyui_base_url.startswith("http")
    assert settings.comfyui_timeout > 0
    assert settings.default_width > 0
    ok(f"Settings load OK (ComfyUI URL: {settings.comfyui_base_url})")
except Exception as e:
    fail("Settings / .env loading", str(e))


# ─────────────────────────────────────────────
# 10. Directory structure
# ─────────────────────────────────────────────
REQUIRED_DIRS = [
    PROJECT_ROOT / "video_engine",
    PROJECT_ROOT / "comfyui",
    PROJECT_ROOT / "workflows",
    PROJECT_ROOT / "models",
    PROJECT_ROOT / "inputs",
    PROJECT_ROOT / "outputs",
    PROJECT_ROOT / "scripts",
    PROJECT_ROOT / "tests",
    PROJECT_ROOT / "docs",
]

for d in REQUIRED_DIRS:
    if d.is_dir():
        ok(f"Directory exists: {d.name}/")
    else:
        fail(f"Directory missing: {d.name}/")

REQUIRED_FILES = [
    PROJECT_ROOT / "README.md",
    PROJECT_ROOT / ".gitignore",
    PROJECT_ROOT / ".env",
    PROJECT_ROOT / ".env.example",
    PROJECT_ROOT / "requirements.txt",
    PROJECT_ROOT / "pytest.ini",
    PROJECT_ROOT / "docs" / "architecture.md",
    PROJECT_ROOT / "docs" / "model_comparison.md",
    PROJECT_ROOT / "docs" / "installation.md",
    PROJECT_ROOT / "docs" / "usage.md",
]

for f in REQUIRED_FILES:
    if f.is_file():
        ok(f"File exists: {f.name}")
    else:
        fail(f"File missing: {f.name}")


# ─────────────────────────────────────────────
# 11. FFprobe availability
# ─────────────────────────────────────────────
import subprocess
try:
    r = subprocess.run(["ffprobe", "-version"], capture_output=True, text=True, timeout=10)
    if r.returncode == 0:
        ver_line = r.stdout.splitlines()[0] if r.stdout else "unknown"
        ok(f"FFprobe available: {ver_line[:55]}")
    else:
        warn("FFprobe returned non-zero exit", "Output validation will not work")
except FileNotFoundError:
    warn("FFprobe not found on PATH", "Install FFmpeg to enable output validation")
except Exception as e:
    warn("FFprobe check error", str(e))


# ─────────────────────────────────────────────
# 12. PyTorch (optional — not expected yet)
# ─────────────────────────────────────────────
try:
    import torch
    cuda = torch.cuda.is_available()
    ok(f"PyTorch {torch.__version__} installed (CUDA: {cuda})")
    if not cuda:
        warn("PyTorch installed but CUDA not available",
             "Install the CUDA build of PyTorch on the GPU machine (Phase 6)")
except ImportError:
    warn("PyTorch not installed",
         "Expected — install the correct CUDA version on the GPU machine in Phase 6")


# ─────────────────────────────────────────────
# Report
# ─────────────────────────────────────────────
W = 66
print()
print("=" * W)
print("  MotionMind AI Video Engine — Environment Verification")
print("  Phase 4")
print("=" * W)
print()

for status, label, detail in results:
    marker = "PASS" if status == "PASS" else "FAIL"
    print(f"  [{marker}]  {label}")
    if detail:
        print(f"         {detail}")

if warnings:
    print()
    print(f"  {'-' * 60}")
    print("  WARNINGS (non-fatal):")
    for label, detail in warnings:
        print(f"  [WARN]  {label}")
        if detail:
            print(f"          {detail}")

print()
print("=" * W)
print(f"  Passed:   {passed}")
print(f"  Failed:   {failed}")
print(f"  Warnings: {len(warnings)}")
print()

if failed == 0:
    print("  Phase 4 environment: READY")
else:
    print("  Phase 4 environment: ISSUES FOUND — fix failures before proceeding")

print("=" * W)
print()

# Write report to file
report_lines = []
for status, label, detail in results:
    report_lines.append(f"[{status}] {label}")
    if detail:
        report_lines.append(f"       {detail}")
for label, detail in warnings:
    report_lines.append(f"[WARN] {label}: {detail}")
report_lines.append(f"\nPassed: {passed}  Failed: {failed}  Warnings: {len(warnings)}")

report_path = PROJECT_ROOT / "environment_report.txt"
report_path.write_text("\n".join(report_lines), encoding="utf-8")
print(f"  Report saved to: {report_path.name}")
print()

sys.exit(0 if failed == 0 else 1)
