"""
scripts/comfyui_check.py
=========================

ComfyUI availability and configuration check — Phase 5.

Checks whether a local (or remote) ComfyUI instance is running,
reports its system stats and GPU info, and lists available models.

Usage
-----
    python scripts/comfyui_check.py
    python scripts/comfyui_check.py --url http://192.168.1.10:8188
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from video_engine.config import settings
from comfyui.connection import ComfyUIConnection


def main():
    parser = argparse.ArgumentParser(description="MotionMind AI — ComfyUI Check")
    parser.add_argument(
        "--url",
        default=None,
        help=f"ComfyUI URL to check (default: {settings.comfyui_base_url})",
    )
    args = parser.parse_args()

    url = args.url or settings.comfyui_base_url
    W = 60

    print("=" * W)
    print("  MotionMind AI Video Engine — ComfyUI Check")
    print("=" * W)
    print(f"  Target: {url}")
    print()

    conn = ComfyUIConnection(base_url=url)

    # 1. Availability
    print("  [1] Checking connection...")
    available = conn.is_available()
    if not available:
        print(f"  [FAIL] ComfyUI is NOT reachable at {url}")
        print()
        print("  Possible causes:")
        print("    - ComfyUI is not running. Start it with: python main.py")
        print("    - Wrong URL or port (default: 8188)")
        print("    - Firewall blocking the connection")
        print("    - ComfyUI is still loading (wait ~30s and retry)")
        print()
        print("  When you have a GPU machine available:")
        print("    1. Install ComfyUI: https://github.com/comfyanonymous/ComfyUI")
        print("    2. Start it: python main.py --listen 0.0.0.0 --port 8188")
        print("    3. Update COMFYUI_BASE_URL in .env")
        print("    4. Re-run this script")
        print("=" * W)
        sys.exit(1)

    print(f"  [OK]   ComfyUI is reachable at {url}")
    print()

    # 2. System stats
    print("  [2] Fetching system stats...")
    try:
        stats = conn.get_system_stats()
        system = stats.get("system", {})
        devices = stats.get("devices", [])

        print(f"  OS:           {system.get('os', 'Unknown')}")
        print(f"  RAM total:    {_fmt_bytes(system.get('ram_total', 0))}")
        print(f"  RAM free:     {_fmt_bytes(system.get('ram_free', 0))}")

        if devices:
            print()
            print(f"  GPU devices ({len(devices)} found):")
            for dev in devices:
                name = dev.get("name", "Unknown")
                dtype = dev.get("type", "?")
                vram_total = dev.get("vram_total", 0)
                vram_free = dev.get("vram_free", 0)
                print(f"    [{dev.get('index', 0)}] {name} ({dtype})")
                print(f"        VRAM total: {_fmt_bytes(vram_total)}")
                print(f"        VRAM free:  {_fmt_bytes(vram_free)}")
        else:
            print("  No GPU devices reported by ComfyUI.")

    except Exception as exc:
        print(f"  [WARN] Could not retrieve system stats: {exc}")

    print()

    # 3. Available models
    print("  [3] Checking available models...")
    models = conn.get_available_models()
    if models:
        print(f"  Found {len(models)} model checkpoint(s):")
        for m in models:
            print(f"    - {m}")
    else:
        print("  No model checkpoints found in ComfyUI.")
        print("  Download the approved model in Phase 6 and place it in")
        print("  ComfyUI/models/checkpoints/ (or diffusion_models/).")

    print()
    print("=" * W)

    # Summary
    if available:
        print("  ComfyUI connection: OK")
        if models:
            print("  Models loaded: YES")
            print("  Ready for Phase 6 (workflow setup).")
        else:
            print("  Models loaded: NO")
            print("  Download models in Phase 6 before running generation.")
    print("=" * W)


def _fmt_bytes(b: int) -> str:
    if b == 0:
        return "0 B"
    gb = b / (1024 ** 3)
    if gb >= 1:
        return f"{gb:.2f} GB"
    mb = b / (1024 ** 2)
    return f"{mb:.1f} MB"


if __name__ == "__main__":
    main()
