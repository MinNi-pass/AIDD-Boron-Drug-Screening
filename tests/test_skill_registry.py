"""Tests for the project-local scientific skill registry."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

import pytest

from src.pipeline.skill_registry import (
    get_skill_names_for_step,
    inspect_project_skills,
    validate_project_skills,
)

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TMP_ROOT = ROOT / "tests" / "_tmp"


def test_dock_step_skill_registry_contains_diffdock_and_rdkit() -> None:
    """Docking should declare the boron-aware chemistry and docking skills."""

    skills = get_skill_names_for_step("dock")
    assert "diffdock" in skills
    assert "rdkit" in skills
    assert "datamol" in skills


def test_validate_project_skills_requires_skill_md() -> None:
    """Validation should fail when a skill directory lacks SKILL.md."""

    run_dir = LOCAL_TMP_ROOT / f"skill_registry_{uuid.uuid4().hex}"
    (run_dir / "rdkit").mkdir(parents=True, exist_ok=True)
    try:
        with pytest.raises(FileNotFoundError, match="missing SKILL.md"):
            validate_project_skills(["rdkit"], skills_dir=run_dir)
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def test_inspect_project_skills_reports_installed_entries() -> None:
    """Inspection should preserve install status and project paths."""

    run_dir = LOCAL_TMP_ROOT / f"skill_registry_{uuid.uuid4().hex}"
    skill_dir = run_dir / "rdkit"
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text("# rdkit\n", encoding="utf-8")

    try:
        records = inspect_project_skills(run_dir, ["rdkit"])
        assert len(records) == 1
        assert records[0]["skill"] == "rdkit"
        assert records[0]["installed"] is True
        assert records[0]["has_skill_md"] is True
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)
