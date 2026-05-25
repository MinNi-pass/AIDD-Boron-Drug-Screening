"""Legacy compatibility wrapper for the boron analysis CLI."""

from __future__ import annotations

from src.curation.boron_analysis import *  # noqa: F401,F403


if __name__ == "__main__":
    raise SystemExit(main())
