"""Path and filename helpers used across the workflow."""

from __future__ import annotations


def sanitize_filename(value: str) -> str:
    """Convert an identifier into a filesystem-safe file stem."""
    safe = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in value.strip())
    return safe[:80] or "molecule"
