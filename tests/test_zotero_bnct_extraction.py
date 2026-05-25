"""Tests for the Zotero BNCT literature extraction workflow."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from src.curation.literature_extraction import (  # noqa: E402
    DEFAULT_SCHEMA_VERSION,
    STRUCTURED_BLOCK_END,
    STRUCTURED_BLOCK_START,
    build_records,
    extract_structured_json_block,
    iter_parsed_notes,
    process_zotero_export,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "zotero_bnct_export_minimal.json"
HAS_RDKIT = importlib.util.find_spec("rdkit") is not None
LOCAL_TMP_ROOT = ROOT / "tests" / "_tmp"


def load_fixture() -> list[dict]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def make_local_tmp_dir() -> Path:
    LOCAL_TMP_ROOT.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="zotero_bnct_", dir=str(LOCAL_TMP_ROOT)))


def test_extract_structured_json_block_from_html() -> None:
    """Structured JSON should be parsed from an HTML note wrapper."""
    note_html = (
        "<div><p>Header</p><pre>"
        f"{STRUCTURED_BLOCK_START}\n"
        '{"schema_version":"1.0","extraction_status":"ai_extracted_review_needed","paper":{},"compounds":[]}\n'
        f"{STRUCTURED_BLOCK_END}</pre></div>"
    )

    payload = extract_structured_json_block(note_html)

    assert payload["schema_version"] == "1.0"
    assert payload["compounds"] == []


def test_extract_structured_json_block_missing_markers_raises() -> None:
    """Missing block markers should fail clearly."""
    with pytest.raises(ValueError, match="Missing structured JSON markers"):
        extract_structured_json_block("<p>no machine block</p>")


def test_invalid_json_note_is_audited() -> None:
    """Invalid JSON payloads should not crash note collection and must reach audit."""
    export = [
        {
            "itemType": "journalArticle",
            "key": "P1",
            "title": "Broken note paper",
            "notes": [
                {
                    "itemType": "note",
                    "key": "N1",
                    "note": f"<pre>{STRUCTURED_BLOCK_START}{{bad json}}{STRUCTURED_BLOCK_END}</pre>",
                }
            ],
        }
    ]
    audit_rows: list[dict[str, str]] = []

    parsed = iter_parsed_notes(export, schema_version=DEFAULT_SCHEMA_VERSION, audit_rows=audit_rows)

    assert parsed == []
    assert len(audit_rows) == 1
    assert audit_rows[0]["stage"] == "parse_note"
    assert "Invalid structured JSON block" in audit_rows[0]["failure_reason"]


def test_build_records_expands_compounds_and_synthesis() -> None:
    """Multiple compounds and synthesis records should be expanded into separate rows."""
    export = load_fixture()
    audit_rows: list[dict[str, str]] = []
    parsed = iter_parsed_notes(export, schema_version=DEFAULT_SCHEMA_VERSION, audit_rows=audit_rows)

    paper_rows, compound_rows, synthesis_rows, training_rows = build_records(
        parsed_notes=parsed,
        run_standardization=True,
        audit_rows=audit_rows,
    )

    assert len(paper_rows) == 1
    assert len(compound_rows) == 2
    assert len(synthesis_rows) == 2
    assert len(training_rows) == 2
    assert training_rows[0]["source_id"] == "10.1000/bnct.2026.1"
    assert training_rows[0]["compound_id"] == "zotero_PAPER123_bpa_analogue_a_1"
    if HAS_RDKIT:
        assert training_rows[0]["smiles_std"]
        assert training_rows[0]["boron_count"] == 1
    else:
        assert training_rows[0]["smiles_std"] == ""
    assert any(row["compound_id"] == "zotero_PAPER123_broken_boron_entry_2" for row in training_rows)
    assert any(row["stage"] == "standardize_smiles" for row in audit_rows)


def test_process_zotero_export_writes_layered_outputs() -> None:
    """The processor should write layered CSV outputs plus an audit report."""
    tmp_path = make_local_tmp_dir()
    try:
        outputs = process_zotero_export(
            input_path=FIXTURE_PATH,
            output_dir=tmp_path,
            run_standardization=True,
            schema_version=DEFAULT_SCHEMA_VERSION,
        )

        expected_keys = {"paper_csv", "compound_csv", "synthesis_csv", "training_csv", "audit_csv", "raw_copy"}
        assert expected_keys.issubset(outputs)
        for key in expected_keys:
            assert outputs[key].exists(), key

        training = pd.read_csv(outputs["training_csv"])
        assert {"compound_id", "smiles_raw", "smiles_std", "source", "source_id", "retrieval_date"}.issubset(training.columns)
        assert len(training) == 2
        assert (training["source"] == "zotero_literature").all()
        if HAS_RDKIT:
            assert training.loc[0, "smiles_std"]

        synthesis = pd.read_csv(outputs["synthesis_csv"])
        assert len(synthesis) == 2

        audit = pd.read_csv(outputs["audit_csv"])
        assert any(audit["stage"] == "standardize_smiles")
    finally:
        shutil.rmtree(tmp_path, ignore_errors=True)


def test_cli_smoke_for_zotero_bnct_export() -> None:
    """The CLI entrypoint should produce the expected CSV outputs."""
    tmp_path = make_local_tmp_dir()
    script_path = ROOT / "scripts" / "export_zotero_bnct_csv.py"
    try:
        completed = subprocess.run(
            [
                sys.executable,
                str(script_path),
                "--input-zotero-json",
                str(FIXTURE_PATH),
                "--output-dir",
                str(tmp_path),
                "--run-standardization",
                "--schema-version",
                DEFAULT_SCHEMA_VERSION,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        assert completed.returncode == 0, completed.stderr

        training_paths = list((tmp_path / "00_Data" / "processed" / "literature_curations").glob("bnct_training_compounds_*.csv"))
        assert len(training_paths) == 1

        training = pd.read_csv(training_paths[0])
        assert "compound_id" in training.columns
        assert training.loc[0, "source"] == "zotero_literature"
    finally:
        shutil.rmtree(tmp_path, ignore_errors=True)
