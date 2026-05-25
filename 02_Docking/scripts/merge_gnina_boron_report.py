"""Merge CNN-prioritized gnina docking results with the boron analysis report."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
root_str = str(ROOT)
if root_str not in sys.path:
    sys.path.insert(0, root_str)

from src.docking.gnina_runner import load_gnina_config
from src.docking.ranking import merge_with_boron_report
from src.utils.logging import configure_cli_logging


def main() -> int:
    """Create 02_Docking/results/csv/final_ranked_candidates.csv."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        default="02_Docking/configs/gnina_boron.yaml",
        help="Path to the gnina boron workflow YAML config.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    args = parser.parse_args()

    configure_cli_logging(args.verbose)

    try:
        config = load_gnina_config(args.config)
        merge_cfg = config.get("merge", {})
        docking_csv = Path(str(merge_cfg.get("docking_results_csv", "02_Docking/results/csv/docking_results.csv"))).expanduser().resolve()
        boron_report = Path(str(merge_cfg.get("boron_report_json", "03_Boron_Analysis/reports/boron_safety_report.json"))).expanduser().resolve()
        final_csv = Path(str(merge_cfg.get("final_ranked_csv", "02_Docking/results/csv/final_ranked_candidates.csv"))).expanduser().resolve()

        if not docking_csv.exists():
            raise FileNotFoundError(f"Docking results CSV does not exist: {docking_csv}")

        docking_frame = pd.read_csv(docking_csv)
        merged = merge_with_boron_report(docking_frame, boron_report)
        final_csv.parent.mkdir(parents=True, exist_ok=True)
        merged.to_csv(final_csv, index=False)
        print(f"merged final candidates: {final_csv}")
        return 0
    except Exception as exc:
        print(f"failed to merge gnina and boron analysis outputs: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
