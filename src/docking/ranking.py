"""Ranking and merge helpers for boron-aware gnina results."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

PRIMARY_SORT_COLUMNS = ["cnn_score", "cnn_affinity", "minimized_affinity"]


def ensure_warning_column(frame: pd.DataFrame) -> pd.DataFrame:
    """Ensure the ranking frame always carries a warning column."""
    working = frame.copy()
    if "warning" not in working.columns:
        working["warning"] = ""
    working["warning"] = working["warning"].fillna("").astype(str)
    return working


def normalize_gnina_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize score columns for downstream ranking."""
    working = ensure_warning_column(frame)
    for column in PRIMARY_SORT_COLUMNS:
        if column not in working.columns:
            working[column] = pd.NA
        working[column] = pd.to_numeric(working[column], errors="coerce")
    return working


def select_best_pose_per_ligand(frame: pd.DataFrame) -> pd.DataFrame:
    """Select the best pose per ligand using CNN-first sorting."""
    working = normalize_gnina_frame(frame)
    ranked = working.sort_values(
        by=["cnn_score", "cnn_affinity", "minimized_affinity", "pose_index"],
        ascending=[False, False, True, True],
        na_position="last",
    )
    best = ranked.groupby("compound_id", as_index=False, sort=False).first()
    return best


def rank_candidates(frame: pd.DataFrame) -> pd.DataFrame:
    """Assign final ranks with CNN-derived terms taking priority."""
    best = select_best_pose_per_ligand(frame)
    ranked = best.sort_values(
        by=["cnn_score", "cnn_affinity", "minimized_affinity", "compound_id"],
        ascending=[False, False, True, True],
        na_position="last",
    ).reset_index(drop=True)
    ranked.insert(0, "rank", range(1, len(ranked) + 1))
    ranked["ranking_basis"] = ranked.apply(_infer_ranking_basis, axis=1)
    return ranked


def _infer_ranking_basis(row: pd.Series) -> str:
    """Annotate which score family drove the final ranking position."""
    if pd.notna(row.get("cnn_score")):
        return "cnn_score"
    if pd.notna(row.get("cnn_affinity")):
        return "cnn_affinity"
    return "minimized_affinity"


def load_boron_report(report_path: str | Path) -> pd.DataFrame:
    """Load and flatten the boron analysis JSON output."""
    path = Path(report_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Boron analysis report does not exist: {path}")

    payload = json.loads(path.read_text(encoding="utf-8"))
    molecules = payload.get("molecules", [])
    rows: list[dict[str, Any]] = []
    for record in molecules:
        rows.append(
            {
                "compound_id": record.get("compound_id", ""),
                "boron_atom_count": record.get("boron_atom_count"),
                "boron_chemotype": record.get("boron_chemotype"),
                "boric_acid_equivalent_percent": record.get("boric_acid_equivalent_percent"),
                "boron_load_risk_flag": record.get("boron_load_risk_flag", record.get("toxicity_risk")),
                "toxicity_risk": record.get("toxicity_risk"),
                "bbb_score": (record.get("bbb_penetration") or {}).get("bbb_score"),
                "bbb_label": (record.get("bbb_penetration") or {}).get("bbb_label"),
            }
        )
    return pd.DataFrame(rows)


def merge_with_boron_report(docking_frame: pd.DataFrame, boron_report_path: str | Path) -> pd.DataFrame:
    """Merge ranked docking candidates with the boron analysis report."""
    docking = rank_candidates(docking_frame)
    boron = load_boron_report(boron_report_path)
    if boron.empty:
        return docking
    return docking.merge(boron, on="compound_id", how="left")
