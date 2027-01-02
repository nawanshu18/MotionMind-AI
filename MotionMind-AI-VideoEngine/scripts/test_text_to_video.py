"""
scripts/test_text_to_video.py
==============================

Manual text-to-video generation test — Phase 8.

Runs a real generation against a live ComfyUI instance.
Set DRY_RUN=false in .env and ensure ComfyUI is running with the
correct model loaded before executing this script.

Usage
-----
    python scripts/test_text_to_video.py
    python scripts/test_text_to_video.py --prompt "A calm ocean at dusk" --duration 4
    python scripts/test_text_to_video.py --dry-run
"""

import sys
import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def main():
    parser = argparse.ArgumentParser(
        description="MotionMind AI — Text-to-Video Manual Test"
    )
    parser.add_argument(
        "--prompt",
        default="Aerial mountain landscape at golden hour, slow camera pan",
        help="Text prompt for generation",
    )
    parser.add_argument(
        "--negative-prompt",
        default=None,
        help="Negative prompt (optional)",
    )
    parser.add_argument("--duration", type=float, default=5.0, help="Duration in seconds")
    parser.add_argument("--width", type=int, default=832, help="Output width")
    parser.add_argument("--height", type=int, default=480, help="Output height")
    parser.add_argument("--fps", type=int, default=16, help="Frames per second")
    parser.add_argument("--seed", type=int, default=-1, help="Seed (-1 = random)")
    parser.add_argument(
        "--workflow",
        default=None,
        help="Workflow name override (default: model default)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in dry-run mode (no ComfyUI needed)",
    )
    args = parser.parse_args()

    W = 64
    print("=" * W)
    print("  MotionMind AI — Text-to-Video Test")
    print("=" * W)

    # Apply dry-run override if requested via CLI flag
    from video_engine import config
    if args.dry_run:
        config.settings.dry_run = True
        print("  Mode: DRY RUN (no ComfyUI)")
    else:
        print(f"  Mode: LIVE | ComfyUI: {config.settings.comfyui_base_url}")

    print(f"  Prompt:   {args.prompt[:60]}")
    print(f"  Size:     {args.width}x{args.height} @ {args.fps}fps")
    print(f"  Duration: {args.duration}s")
    print(f"  Seed:     {args.seed}")
    print("=" * W)
    print()

    # Check ComfyUI connection first (unless dry-run)
    if not config.settings.dry_run:
        from comfyui.connection import ComfyUIConnection
        conn = ComfyUIConnection()
        if not conn.is_available():
            print(f"[FAIL] ComfyUI is not reachable at {config.settings.comfyui_base_url}")
            print()
            print("  Start ComfyUI first:")
            print("    python main.py --listen 127.0.0.1 --port 8188")
            print()
            print("  Or run with --dry-run for a pipeline test without ComfyUI.")
            sys.exit(1)
        print("[OK]  ComfyUI is reachable.")

        # List available models
        models = conn.get_available_models()
        if models:
            print(f"[OK]  ComfyUI models: {models}")
        else:
            print("[WARN] No models found in ComfyUI checkpoints.")
            print("       Download the model in Phase 6 and restart ComfyUI.")

    print()
    print("  Running generation...")
    print()

    import time
    from video_engine.engine import VideoEngine

    engine = VideoEngine()
    t_start = time.monotonic()

    result = engine.generate_video(
        prompt=args.prompt,
        negative_prompt=args.negative_prompt,
        duration=args.duration,
        width=args.width,
        height=args.height,
        fps=args.fps,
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
            print(f"  Duration:   {m.duration or '?'}s (actual)")
            print(f"  FPS:        {m.fps or '?'}")
            print(f"  Frames:     {m.frame_count or '?'}")
            print(f"  File size:  {(m.file_size or 0) / 1024:.1f} KB")
        print()
        print("  [PASS] Generation successful.")
    else:
        print(f"  Error:      {result.error}")
        print()
        print("  [FAIL] Generation failed.")
        sys.exit(1)

    print("=" * W)

    # Save result JSON
    result_path = PROJECT_ROOT / "outputs" / f"test_t2v_{result.job_id[:8]}_result.json"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(
        json.dumps(result.to_dict(), indent=2, default=str),
        encoding="utf-8",
    )
    print(f"  Result JSON saved to: {result_path.name}")


if __name__ == "__main__":
    main()
