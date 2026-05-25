"""Legacy compatibility wrapper for the docking batch CLI."""

from __future__ import annotations

from src.docking.batch import *  # noqa: F401,F403


if __name__ == "__main__":
    raise SystemExit(main())
