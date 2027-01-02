"""
scripts/test_multi_scene.py
============================

Manual multi-scene generation test — Phase 10.

Submits the canonical MotionMind AI demo scene payload and reports
per-scene results. Clips are NOT merged here.

Usage
-----
    python scripts/test_multi_scene.py
    python scripts/test_multi_scene.py --dry-run
    python scripts/test_multi_scene.py --project path/to/scenes.json
"""

import sys
import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

DEMO_PROJECT = {
    "project_id": "motionmind_demo_001",
    "scenes": [
        {
            "scene_id": 1,
            "prompt": "Aerial mountain landscape at golden sunrise, slow camera pan right",
            "duration": 5,
        },
        {
            "scene_id": 2,
            "prompt": "A beautiful waterfall cascading down mossy rocks in a green forest",
            "duration": 5,
        },
        {
            "scene_id": 3,
            "prompt": "City skyline at night with glittering lights reflecting on a river",
            "duration": 4,
        },
    ],
    "default_width": 832,
    "default_height": 480,
    "default_fps": 16,
}


def main():
    parser = argparse.ArgumentParser(
        description="MotionMind AI — Multi-Scene Generation Test"
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--project",
        default=None,
        help="Path to a custom project JSON file",
    )
    args = parser.parse_args()

    W = 64
    print("=" * W)
    print("  MotionMind AI — Multi-Scene Generation Test")
    print("=" * W)

    from video_engine import config
    if args.dry_run:
        config.settings.dry_run = True
        print("  Mode: DRY RUN")
    else:
        print(f"  Mode: LIVE | ComfyUI: {config.settings.comfyui_base_url}")

    # Load project data
    if args.project:
        project_path = Path(args.project)
        if not project_path.exists():
            print(f"[FAIL] Project file not found: {project_path}")
            sys.exit(1)
        project_data = json.loads(project_path.read_text(encoding="utf-8"))
        print(f"  Project file: {project_path}")
    else:
        project_data = DEMO_PROJECT
        print("  Project: built-in demo (3 scenes)")

    print(f"  Scenes: {len(project_data['scenes'])}")
    for scene in project_data["scenes"]:
        label = "(i2v)" if scene.get("image_path") else "(t2v)"
        print(f"    [{scene['scene_id']}] {label} {scene['prompt'][:55]}")

    print("=" * W)
    print()

    if not config.settings.dry_run:
        from comfyui.connection import ComfyUIConnection
        conn = ComfyUIConnection()
        if not conn.is_available():
            print(f"[FAIL] ComfyUI not reachable at {config.settings.comfyui_base_url}")
            sys.exit(1)
        print("[OK]  ComfyUI reachable.")

    print()
    print("  Starting generation...")
    print()

    import time
    from video_engine.engine import VideoEngine

    engine = VideoEngine()
    t_start = time.monotonic()
    multi_result = engine.generate_multiple_scenes(project_data)
    elapsed = time.monotonic() - t_start

    print()
    print("=" * W)
    print("  RESULTS")
    print("=" * W)
    print(f"  Project:   {multi_result.project_id}")
    print(f"  Completed: {multi_result.completed_scenes}/{multi_result.total_scenes}")
    print(f"  Failed:    {multi_result.failed_scenes}")
    print(f"  Wall time: {elapsed:.1f}s")
    print()

    for r in multi_result.results:
        status_tag = "[OK]  " if r.is_successful() else "[FAIL]"
        print(f"  {status_tag} Scene {r.scene_id}")
        if r.is_successful():
            print(f"         Output: {r.output_path}")
            if r.metadata:
                m = r.metadata
                print(
                    f"         {m.codec or '?'} | "
                    f"{m.width or '?'}x{m.height or '?'} | "
                    f"{m.duration or '?'}s | "
                    f"{m.fps or '?'}fps | "
                    f"{(m.file_size or 0) / 1024:.0f}KB"
                )
        else:
            print(f"         Error: {r.error}")

    print()
    print("=" * W)

    if multi_result.has_failures:
        print("  Some scenes failed. See errors above.")
        print("  Successful clips are still available for Jayesh's video processor.")
    else:
        print("  All scenes generated successfully.")
        print("  Pass output_paths to Jayesh's video processing module for composition.")

    # Save summary JSON
    summary_path = PROJECT_ROOT / "outputs" / f"multi_scene_{multi_result.project_id}_summary.json"
    summary_path.parent.mkdir(exist_ok=True)
    summary_path.write_text(
        json.dumps(multi_result.summary(), indent=2, default=str),
        encoding="utf-8",
    )
    print(f"  Summary saved: {summary_path.name}")
    print("=" * W)

    sys.exit(0 if not multi_result.has_failures else 1)


if __name__ == "__main__":
    main()
