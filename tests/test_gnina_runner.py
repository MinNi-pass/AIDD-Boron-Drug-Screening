"""Tests for the boron-aware gnina runner layer."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.docking.batch import find_tool
from src.docking.gnina_runner import build_gnina_command, resolve_gnina_executable


def test_build_gnina_command_prefers_cnn_rescore() -> None:
    """Runner commands should default to CNN rescoring while retaining empirical scoring."""
    command = build_gnina_command(
        gnina_exe="gnina",
        receptor="receptor.pdb",
        ligand="ligand.pdbqt",
        output_sdf="out.sdf",
        box_mode="center_size",
        center=(1.0, 2.0, 3.0),
        size=(20.0, 21.0, 22.0),
        cnn_scoring="rescore",
        scoring="vina",
    )

    assert "--cnn_scoring" in command
    assert "rescore" in command
    assert "--scoring" in command
    assert "vina" in command
    assert "--center_x" in command
    assert "--size_z" in command


def test_resolve_gnina_executable_or_skip() -> None:
    """A real gnina binary should be used when available, otherwise skip cleanly."""
    if find_tool("gnina") is None:
        pytest.skip("gnina binary is not available in this environment")

    resolved = resolve_gnina_executable("gnina")
    assert Path(resolved).name.lower().startswith("gnina")
