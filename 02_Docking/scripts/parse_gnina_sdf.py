"""Parse gnina SDF outputs and write a CNN-prioritized docking CSV."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
root_str = str(ROOT)
if root_str not in sys.path:
    sys.path.insert(0, root_str)

from src.docking.gnina_parser import parse_gnina_directory
from src.docking.gnina_runner import load_gnina_config
from src.docking.ranking import rank_candidates
from src.utils.logging import configure_cli_logging


def main() -> int:
    """Parse gnina SDF files into 02_Docking/results/csv/docking_results.csv."""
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
        gnina_cfg = config.get("gnina", {})
        merge_cfg = config.get("merge", {})
        sdf_dir = Path(str(gnina_cfg.get("output_dir", "02_Docking/results/sdf"))).expanduser().resolve()
        output_csv = Path(str(merge_cfg.get("docking_results_csv", "02_Docking/results/csv/docking_results.csv"))).expanduser().resolve()
        output_csv.parent.mkdir(parents=True, exist_ok=True)

        parsed = parse_gnina_directory(sdf_dir)
        ranked = rank_candidates(parsed)
        ranked.to_csv(output_csv, index=False)
        print(f"parsed docking results: {output_csv}")
        return 0
    except Exception as exc:
        print(f"failed to parse gnina SDF outputs: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
