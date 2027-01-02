"""
scripts/test_image_to_video.py
===============================

Manual image-to-video generation test — Phase 9.

Usage
-----
    python scripts/test_image_to_video.py --image inputs/my_scene.png
    python scripts/test_image_to_video.py --image inputs/frame.png --prompt "Camera pans right"
    python scripts/test_image_to_video.py --dry-run --image inputs/frame.png
"""

import sys
import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def main():
    parser = argparse.ArgumentParser(
        description="MotionMind AI — Image-to-Video Manual Test"
    )
    parser.add_argument(
        "--image",
        required=True,
        help="Path to the input image file (.png, .jpg, .webp)",
    )
    parser.add_argument(
        "--prompt",
        default="Camera slowly pans across the scene",
        help="Motion prompt describing desired movement",
    )
    parser.add_argument(
        "--negative-prompt",
        default=None,
        help="Negative prompt (optional)",
    )
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=-1)
    parser.add_argument("--workflow", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    W = 64
    print("=" * W)
    print("  MotionMind AI — Image-to-Video Test")
    print("=" * W)

    # Validate image path
    image_path = Path(args.image)
    if not image_path.exists():
        print(f"[FAIL] Image not found: {image_path}")
        print()
        print("  Place your input image in the inputs/ directory.")
        print("  Example: inputs/scene_frame.png")
        sys.exit(1)

    from video_engine import config
    if args.dry_run:
        config.settings.dry_run = True
        print("  Mode: DRY RUN (no ComfyUI)")
    else:
        print(f"  Mode: LIVE | ComfyUI: {config.settings.comfyui_base_url}")

    print(f"  Image:    {image_path}")
    print(f"  Prompt:   {args.prompt[:60]}")
    print(f"  Duration: {args.duration}s | Seed: {args.seed}")
    print("=" * W)
    print()

    if not config.settings.dry_run:
        from comfyui.connection import ComfyUIConnection
        conn = ComfyUIConnection()
        if not conn.is_available():
            print(f"[FAIL] ComfyUI not reachable at {config.settings.comfyui_base_url}")
            sys.exit(1)
        print("[OK]  ComfyUI is reachable.")
        models = conn.get_available_models()
        if models:
            print(f"[OK]  Models: {models}")
        else:
            print("[WARN] No models found in ComfyUI.")

    print()
    print("  Running generation...")
    print()

    import time
    from video_engine.engine import VideoEngine

    engine = VideoEngine()
    t_start = time.monotonic()

    result = engine.generate_video_from_image(
        image_path=str(image_path.resolve()),
        motion_prompt=args.prompt,
        negative_prompt=args.negative_prompt,
        duration=args.duration,
        seed=args.seed,
        workflow_name=args.workflow,
    )

    elapsed = time.monotonic() - t_start

    print("=" * W)
    print("  RESULT")
    print("=" * W)
    print(f"  Status:     {result.status.value}")
    print(f"  Job ID:     {result.job_id[:8]}")
    print(f"  Wall time:  {elapsed:.1f}s")

    if result.is_successful():
        print(f"  Output:     {result.output_path}")
        if result.metadata:
            m = result.metadata
            print(f"  Codec:      {m.codec or 'unknown'}")
            print(f"  Resolution: {m.width or '?'}x{m.height or '?'}")
            print(f"  Duration:   {m.duration or '?'}s")
            print(f"  FPS:        {m.fps or '?'}")
            print(f"  File size:  {(m.file_size or 0) / 1024:.1f} KB")
        print()
        print("  [PASS] Generation successful.")
    else:
        print(f"  Error:      {result.error}")
        print()
        print("  [FAIL] Generation failed.")
        sys.exit(1)

    print("=" * W)

    result_path = PROJECT_ROOT / "outputs" / f"test_i2v_{result.job_id[:8]}_result.json"
    result_path.parent.mkdir(exist_ok=True)
    result_path.write_text(
        json.dumps(result.to_dict(), indent=2, default=str),
        encoding="utf-8",
    )
    print(f"  Result JSON: {result_path.name}")


if __name__ == "__main__":
    main()
