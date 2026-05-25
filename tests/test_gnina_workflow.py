"""Tests for pipeline-level gnina workflow helpers."""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

import pandas as pd
import yaml

from src.pipeline.gnina_workflow import (
    merge_boron_analysis_into_docking,
    prepare_gnina_pipeline_config,
)

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TMP_ROOT = ROOT / "tests" / "_tmp"


def test_prepare_gnina_pipeline_config_enforces_cnn_priority() -> None:
    """Rendered gnina configs should preserve the boron-aware CNN-first policy."""

    run_dir = LOCAL_TMP_ROOT / f"gnina_workflow_{uuid.uuid4().hex}"
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        base_config = run_dir / "gnina.yaml"
        base_config.write_text(
            yaml.safe_dump(
                {
                    "gnina": {"executable": "gnina", "scoring": "vina"},
                    "boron_policy": {},
                    "ranking": {},
                    "merge": {},
                },
                sort_keys=False,
            ),
            encoding="utf-8",
        )

        rendered = prepare_gnina_pipeline_config(
            base_config_path=base_config,
            receptor=run_dir / "receptor.pdb",
            ligand_dir=run_dir / "ligands",
            center=(1.0, 2.0, 3.0),
            size=(20.0, 21.0, 22.0),
            output_root=run_dir / "run",
            boron_report_path=run_dir / "run" / "boron_safety_report.json",
        )

        payload = yaml.safe_load(rendered.read_text(encoding="utf-8"))
        assert payload["gnina"]["cnn_scoring"] == "rescore"
        assert payload["boron_policy"]["allow_boron"] is True
        assert payload["ranking"]["primary_score"] == "cnn_score"
        assert payload["merge"]["final_ranked_csv"].endswith("final_ranked_candidates.csv")
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def test_merge_boron_analysis_into_docking_writes_final_csv() -> None:
    """Merged outputs should retain docking warnings and boron risk annotations."""

    run_dir = LOCAL_TMP_ROOT / f"gnina_workflow_{uuid.uuid4().hex}"
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        docking_csv = run_dir / "docking_results.csv"
        pd.DataFrame(
            [
                {
                    "compound_id": "ligand_a",
                    "ligand_name": "ligand_a",
                    "pose_index": 1,
                    "cnn_score": 0.91,
                    "cnn_affinity": 7.2,
                    "minimized_affinity": -7.4,
                    "warning": "boron_ligand;possible_ood_risk",
                }
            ]
        ).to_csv(docking_csv, index=False)

        boron_report = run_dir / "boron_safety_report.json"
        boron_report.write_text(
            json.dumps(
                {
                    "molecules": [
                        {
                            "compound_id": "ligand_a",
                            "boron_atom_count": 1,
                            "boric_acid_equivalent_percent": 12.3,
                            "boron_load_risk_flag": "low",
                            "bbb_penetration": {"bbb_score": 0.6, "bbb_label": "uncertain"},
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )

        final_csv = run_dir / "final_ranked_candidates.csv"
        merged_path = merge_boron_analysis_into_docking(docking_csv, boron_report, final_csv)

        assert merged_path == final_csv.resolve()
        merged = pd.read_csv(final_csv)
        assert merged.loc[0, "compound_id"] == "ligand_a"
        assert "possible_ood_risk" in merged.loc[0, "warning"]
        assert merged.loc[0, "boron_load_risk_flag"] == "low"
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)
