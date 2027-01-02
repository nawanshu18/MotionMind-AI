# conftest.py
# Pytest configuration for MotionMind AI Video Engine tests.
#
# Adds the project root to sys.path so that video_engine and comfyui
# packages can be imported without installing the package.
#
# Pytest markers:
#   unit        -- Mocked unit tests (no external dependencies)
#   integration -- Tests against a running ComfyUI instance
#   generation  -- Tests that run actual model generation

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))
