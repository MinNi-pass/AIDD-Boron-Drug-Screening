"""Tests for the skills audit script."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import types
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TMP_ROOT = ROOT / "tests" / "_tmp"
SCRIPT_PATH = ROOT / "scripts" / "check_skills.py"


def load_check_skills_module() -> types.ModuleType:
    """Load the audit script as a module for unit testing."""

    spec = importlib.util.spec_from_file_location("check_skills_script", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@contextmanager
def temp_run_dir(prefix: str) -> Iterator[Path]:
    """Create and clean a test-local temporary directory."""

    run_dir = LOCAL_TMP_ROOT / f"{prefix}_{uuid.uuid4().hex}"
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        yield run_dir
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def test_inspect_skills_root_handles_missing_directory() -> None:
    """Missing Skills directory should not break the audit payload."""

    module = load_check_skills_module()
    run_dir = LOCAL_TMP_ROOT / f"missing_skills_{uuid.uuid4().hex}"
    try:
        result = module.inspect_skills_root(run_dir)
        assert result["root_exists"] is False
        assert result["items"] == []
        assert result["missing_from_registry"] == []
        assert result["missing_on_disk"] == []
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def test_inspect_skills_root_marks_missing_files() -> None:
    """Skill entries should record missing SKILL.md, README and requirements."""

    module = load_check_skills_module()
    with temp_run_dir("skills_root") as run_dir:
        skill_dir = run_dir / "rdkit"
        skill_dir.mkdir(parents=True, exist_ok=True)

        result = module.inspect_skills_root(run_dir)
        assert len(result["items"]) == 1
        item = result["items"][0]
        assert item["name"] == "rdkit"
        assert item["has_skill_md"] is False
        assert item["has_readme"] is False
        assert item["has_requirements"] is False


def test_inspect_registry_records_unimportable_file() -> None:
    """Registry that exists but cannot be imported should still be reported."""

    module = load_check_skills_module()
    with temp_run_dir("registry_bad") as run_dir:
        registry_path = run_dir / "skill_registry.py"
        registry_path.write_text("def broken(:\n", encoding="utf-8")

        result = module.inspect_registry(registry_path)
        assert result["exists"] is True
        assert result["readable"] is True
        assert result["importable"] is False
        assert result["error"]


def test_align_skills_and_registry_reports_mismatch() -> None:
    """Disk-only and registry-only skills should be reported separately."""

    module = load_check_skills_module()
    with temp_run_dir("skills_align") as run_dir:
        skill_dir = run_dir / "rdkit"
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text("# rdkit\n", encoding="utf-8")

        skills_info = module.inspect_skills_root(run_dir)
        registry_info = {
            "registered_skills": ["rdkit", "datamol"],
            "registry_only_skills": [],
            "disk_only_skills": [],
        }
        module.align_skills_and_registry(skills_info, registry_info)

        assert skills_info["missing_from_registry"] == []
        assert skills_info["missing_on_disk"] == ["datamol"]
        assert registry_info["registry_only_skills"] == ["datamol"]
        assert registry_info["disk_only_skills"] == []


def test_check_python_packages_marks_missing_module(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing Python packages should not crash the audit."""

    module = load_check_skills_module()

    def fake_find_spec(name: str) -> None:
        return None

    def fake_version(name: str) -> str:
        raise module.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(module.importlib.util, "find_spec", fake_find_spec)
    monkeypatch.setattr(module.metadata, "version", fake_version)

    result = module.check_python_packages({"deepchem": module.PACKAGE_SPECS["deepchem"]})
    assert result["deepchem"]["installed"] is False
    assert result["deepchem"]["module_importable"] is False


def test_check_cli_tools_falls_back_to_wsl_for_gnina(monkeypatch: pytest.MonkeyPatch) -> None:
    """gnina missing on Windows PATH should still be detected in WSL."""

    module = load_check_skills_module()

    def fake_which(name: str) -> str | None:
        mapping = {
            "gnina": None,
            "wsl.exe": r"C:\Windows\System32\wsl.exe",
        }
        return mapping.get(name)

    def fake_run_command(command: list[str], cwd: Path | None = None, timeout: int = 15) -> subprocess.CompletedProcess[str]:
        if command[:3] == ["wsl.exe", "sh", "-lc"] and "command -v gnina" in command[3]:
            return subprocess.CompletedProcess(command, 0, stdout="/usr/local/bin/gnina\n", stderr="")
        if command[:3] == ["wsl.exe", "sh", "-lc"] and "gnina --version" in command[3]:
            return subprocess.CompletedProcess(command, 0, stdout="gnina 1.3.2\n", stderr="")
        raise AssertionError(f"unexpected command: {command}")

    monkeypatch.setattr(module.shutil, "which", fake_which)
    monkeypatch.setattr(module, "run_command", fake_run_command)

    result = module.check_cli_tools(["gnina"])
    assert result["gnina"]["found"] is True
    assert result["gnina"]["location"] == "wsl"
    assert result["gnina"]["path"] == "wsl:/usr/local/bin/gnina"
    assert result["gnina"]["version"] == "gnina 1.3.2"


def test_render_markdown_report_contains_required_sections() -> None:
    """Markdown report should contain the required audit sections."""

    module = load_check_skills_module()
    payload = {
        "timestamp": "2026-04-08T00:00:00+00:00",
        "system": {
            "platform": "Windows",
            "platform_release": "11",
            "platform_version": "test",
            "machine": "x86_64",
            "processor": "test",
            "python_executable": "python",
            "python_version": "3.11",
            "cwd": "F:/repo",
        },
        "python_packages": {
            "torch": {"installed": True, "module_importable": True, "version": "2.0", "import_error": ""},
        },
        "cli_tools": {
            "gnina": {"found": False, "path": "", "version": "", "version_source": "", "error": "missing"},
        },
        "gpu": {
            "torch_available": True,
            "torch_cuda_is_available": False,
            "torch_cuda_version": "",
            "cudnn_available": False,
            "cudnn_version": "",
            "device_count": 0,
            "device_names": [],
            "nvidia_smi_found": False,
            "nvidia_smi_summary": "",
            "errors": [],
        },
        "skills": {
            "root_exists": False,
            "root_path": "F:/repo/Skills",
            "items": [],
            "missing_from_registry": [],
            "missing_on_disk": [],
            "summary": {},
        },
        "registry": {
            "path": "F:/repo/src/pipeline/skill_registry.py",
            "exists": True,
            "readable": True,
            "importable": True,
            "error": "",
            "git_root": "",
            "git_head": "",
            "git_remote": "",
            "registered_skills": [],
            "registry_only_skills": [],
            "disk_only_skills": [],
        },
    }
    payload["summary"] = module.build_summary(payload)

    report = module.render_markdown_report(payload)
    assert "## 总览表" in report
    assert "## 缺失项" in report
    assert "## 风险提示" in report
    assert "## 可复现建议" in report


def test_check_skills_smoke_writes_json_and_markdown() -> None:
    """The CLI should write both audit files successfully."""

    with temp_run_dir("check_skills_smoke") as run_dir:
        json_path = run_dir / "skills_audit.json"
        md_path = run_dir / "skills_audit.md"
        completed = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--json",
                str(json_path),
                "--md",
                str(md_path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        assert completed.returncode == 0, completed.stderr
        assert json_path.exists()
        assert md_path.exists()

        payload = json.loads(json_path.read_text(encoding="utf-8"))
        assert "timestamp" in payload
        assert "summary" in payload
        assert "python_packages" in payload
        assert "Skills Audit Summary" in completed.stdout
