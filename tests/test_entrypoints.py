"""Smoke tests for refactored entrypoints and compatibility layers."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_help(script_path: Path) -> subprocess.CompletedProcess[str]:
    """Run an entrypoint with --help and return the completed process."""
    return subprocess.run(
        [sys.executable, str(script_path), "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_pipeline_entrypoints_show_help() -> None:
    """All pipeline entrypoints should remain callable after the refactor."""
    entrypoints = [
        ROOT / "scripts" / "run_pipeline.py",
        ROOT / "src" / "run_pipeline.py",
        ROOT / "04_Screening_Pipeline" / "run_pipeline.py",
    ]
    for entrypoint in entrypoints:
        completed = run_help(entrypoint)
        assert completed.returncode == 0, completed.stderr
        assert "usage:" in completed.stdout.lower()


def test_legacy_filter_wrapper_preserves_behavior() -> None:
    """Legacy flat modules should still expose the shared filter logic."""
    pytest.importorskip("rdkit")

    import src.molecular_filter as legacy_filter
    from src.curation.filtering import molecule_passes_filters

    descriptor_row = {"MW": 320.0, "LogP": 2.1, "boron_atom_count": 1}
    assert legacy_filter.molecule_passes_filters(descriptor_row) is molecule_passes_filters(descriptor_row)
