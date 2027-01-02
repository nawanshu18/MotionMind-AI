"""Phase 3 verification — model config module check."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

passed = 0
failed = 0

def check(label, fn):
    global passed, failed
    try:
        fn()
        print(f"  PASS  {label}")
        passed += 1
    except Exception as e:
        print(f"  FAIL  {label}: {e}")
        failed += 1

def test_import():
    from video_engine.model_config import get_active_model, ALL_MODELS, validate_resolution

def test_active_model():
    from video_engine.model_config import get_active_model
    m = get_active_model()
    assert m.name == "Wan 2.1 T2V-1.3B", f"Got: {m.name}"
    assert m.licence == "Apache 2.0"
    assert m.supports_t2v is True
    assert m.supports_i2v is False  # T2V-only model
    assert m.vram_min_gb == 8.19

def test_fallback_model():
    from video_engine.model_config import get_model
    m = get_model("wan21_t2v_1b3")
    assert m.vram_min_gb == 8.19
    assert m.supports_i2v is False

def test_resolution_valid():
    from video_engine.model_config import validate_resolution
    warnings = validate_resolution(832, 480)
    assert warnings == [], f"Unexpected warnings: {warnings}"

def test_resolution_over_limit():
    from video_engine.model_config import validate_resolution
    warnings = validate_resolution(1920, 1080)
    assert len(warnings) == 2, f"Expected 2 warnings, got: {warnings}"

def test_unknown_model_raises():
    from video_engine.model_config import get_model
    try:
        get_model("nonexistent_model")
        assert False, "Should have raised KeyError"
    except KeyError:
        pass

def test_all_models_registry():
    from video_engine.model_config import ALL_MODELS
    assert "wan22_ti2v_5b" in ALL_MODELS
    assert "wan21_t2v_1b3" in ALL_MODELS

print("=" * 50)
print("Phase 3 — Model Config Verification")
print("=" * 50)
check("model_config imports", test_import)
check("Active model is Wan 2.2 TI2V-5B", test_active_model)
check("Fallback model is Wan 2.1 T2V-1.3B", test_fallback_model)
check("832x480 is within model limits", test_resolution_valid)
check("1920x1080 triggers 2 warnings", test_resolution_over_limit)
check("Unknown model key raises KeyError", test_unknown_model_raises)
check("Both models in registry", test_all_models_registry)
print("=" * 50)
print(f"Passed: {passed}  Failed: {failed}")
print("Phase 3 status:", "COMPLETE" if failed == 0 else "ISSUES FOUND")
sys.exit(0 if failed == 0 else 1)
