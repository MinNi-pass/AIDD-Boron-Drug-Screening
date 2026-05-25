"""Legacy compatibility wrapper for the unified pipeline CLI."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
project_root_str = str(PROJECT_ROOT)
if project_root_str not in sys.path:
    sys.path.insert(0, project_root_str)

from src.pipeline.runner import *  # noqa: F401,F403


if __name__ == "__main__":
    raise SystemExit(main())
