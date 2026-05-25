"""Helpers for the boron-aware gnina workflow used by the main pipeline."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from src.docking.gnina_parser import parse_gnina_directory
from src.docking.gnina_runner import batch_run_gnina, load_gnina_config
from src.docking.ranking import merge_with_boron_report, rank_candidates

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GNINA_CONFIG = PROJECT_ROOT / "02_Docking" / "configs" / "gnina_boron.yaml"
GNINA_SCORE_COLUMNS = {"cnn_score", "cnn_affinity", "minimized_affinity"}


def prepare_gnina_pipeline_config(
    base_config_path: str | Path,
    receptor: Path,
    ligand_dir: Path,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    output_root: Path,
    boron_report_path: Path,
) -> Path:
    """Materialize a run-specific gnina config aligned with the main pipeline."""

    config = load_gnina_config(base_config_path)
    gnina_cfg = config.setdefault("gnina", {})
    boron_policy = config.setdefault("boron_policy", {})
    ranking_cfg = config.setdefault("ranking", {})
    merge_cfg = config.setdefault("merge", {})

    gnina_root = output_root / "gnina"
    csv_root = gnina_root / "csv"

    gnina_cfg["receptor"] = str(receptor)
    gnina_cfg["ligand_dir"] = str(ligand_dir)
    gnina_cfg["output_dir"] = str(gnina_root / "sdf")
    gnina_cfg["log_dir"] = str(gnina_root / "logs")
    gnina_cfg["csv_dir"] = str(csv_root)
    gnina_cfg["center"] = list(center)
    gnina_cfg["size"] = list(size)
    gnina_cfg["cnn_scoring"] = "rescore"
    gnina_cfg.setdefault("scoring", "vina")

    boron_policy["allow_boron"] = True
    boron_policy["prefer_cnn_score"] = True
    boron_policy["keep_empirical_score_for_reference"] = True
    boron_policy["warning_fields"] = {
        "boron_ligand": "boron_ligand",
        "possible_ood_risk": "possible_ood_risk",
    }

    ranking_cfg["primary_score"] = "cnn_score"
    ranking_cfg["secondary_score"] = "cnn_affinity"
    ranking_cfg["tertiary_score"] = "minimized_affinity"
    ranking_cfg["lower_is_better_for_tertiary"] = True

    merge_cfg["docking_results_csv"] = str(csv_root / "docking_results.csv")
    merge_cfg["final_ranked_csv"] = str(output_root / "final_ranked_candidates.csv")
    merge_cfg["boron_report_json"] = str(boron_report_path)

    output_root.mkdir(parents=True, exist_ok=True)
    rendered_path = output_root / "gnina_pipeline_config.yaml"
    rendered_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return rendered_path


def run_boron_aware_gnina_workflow(config_path: str | Path) -> Path:
    """Run gnina, parse SDF outputs, and write the CNN-prioritized docking CSV."""

    config = load_gnina_config(config_path)
    batch_run_gnina(config_path)

    gnina_cfg = config.get("gnina", {})
    merge_cfg = config.get("merge", {})
    sdf_dir = Path(str(gnina_cfg.get("output_dir", ""))).expanduser().resolve()
    docking_results_csv = Path(str(merge_cfg.get("docking_results_csv", ""))).expanduser().resolve()

    parsed = parse_gnina_directory(sdf_dir)
    ranked = rank_candidates(parsed)
    docking_results_csv.parent.mkdir(parents=True, exist_ok=True)
    ranked.to_csv(docking_results_csv, index=False)
    return docking_results_csv


def merge_boron_analysis_into_docking(
    docking_results_csv: str | Path,
    boron_report_json: str | Path,
    final_ranked_csv: str | Path,
) -> Path | None:
    """Merge a CNN-ranked docking CSV with the boron analysis report when applicable."""

    docking_path = Path(docking_results_csv).expanduser().resolve()
    if not docking_path.exists():
        return None

    docking_frame = pd.read_csv(docking_path)
    if not GNINA_SCORE_COLUMNS.intersection(docking_frame.columns):
        return None

    merged = merge_with_boron_report(docking_frame, boron_report_json)
    output_path = Path(final_ranked_csv).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(output_path, index=False)
    return output_path
