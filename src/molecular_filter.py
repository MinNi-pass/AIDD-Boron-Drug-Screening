"""Legacy compatibility wrapper for the boron screening filter CLI."""

from __future__ import annotations

from src.curation.filtering import *  # noqa: F401,F403


if __name__ == "__main__":
    raise SystemExit(main())
