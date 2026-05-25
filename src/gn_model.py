"""Legacy compatibility wrapper for the GNN training CLI."""

from __future__ import annotations

from src.modeling.gnn import *  # noqa: F401,F403


if __name__ == "__main__":
    raise SystemExit(main())
