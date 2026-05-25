"""Tests for gnina SDF parsing and CNN-first result extraction."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from src.docking.gnina_parser import parse_gnina_sdf
from src.docking.ranking import rank_candidates

ROOT = Path(__file__).resolve().parents[1]
LOCAL_TMP_ROOT = ROOT / "tests" / "_tmp"


def test_parse_gnina_sdf_extracts_scores_and_warnings() -> None:
    """Parser should extract gnina properties and boron-related warnings."""
    run_dir = LOCAL_TMP_ROOT / f"gnina_parser_{uuid.uuid4().hex}"
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        sdf_path = run_dir / "boron_pose.sdf"
        sdf_path.write_text(
            "BPA_pose_1\n"
            "  gnina\n"
            "\n"
            "  1  0  0  0  0  0            999 V2000\n"
            "    0.0000    0.0000    0.0000 B   0  0  0  0  0  0  0  0  0  0  0  0\n"
            "M  END\n"
            "> <minimizedAffinity>\n"
            "-7.4\n"
            "\n"
            "> <CNNscore>\n"
            "0.82\n"
            "\n"
            "> <CNNaffinity>\n"
            "7.1\n"
            "\n"
            "$$$$\n",
            encoding="utf-8",
        )

        parsed = parse_gnina_sdf(sdf_path)
        assert len(parsed) == 1
        assert parsed.loc[0, "compound_id"] == "BPA_pose_1"
        assert parsed.loc[0, "cnn_score"] == 0.82
        assert parsed.loc[0, "cnn_affinity"] == 7.1
        assert parsed.loc[0, "minimized_affinity"] == -7.4
        assert "boron_ligand" in parsed.loc[0, "warning"]
        assert "possible_ood_risk" in parsed.loc[0, "warning"]
    finally:
        if run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)


def test_rank_candidates_prefers_cnn_scores() -> None:
    """Ranking should prioritize CNN-derived columns over empirical affinity."""
    import pandas as pd

    frame = pd.DataFrame(
        [
            {"compound_id": "ligand_a", "ligand_name": "ligand_a", "pose_index": 1, "cnn_score": 0.92, "cnn_affinity": 7.0, "minimized_affinity": -7.0, "warning": ""},
            {"compound_id": "ligand_b", "ligand_name": "ligand_b", "pose_index": 1, "cnn_score": 0.80, "cnn_affinity": 8.5, "minimized_affinity": -9.5, "warning": "boron_ligand;possible_ood_risk"},
        ]
    )

    ranked = rank_candidates(frame)
    assert ranked.loc[0, "compound_id"] == "ligand_a"
    assert ranked.loc[0, "ranking_basis"] == "cnn_score"
