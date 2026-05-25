"""Run a boron-aware gnina batch workflow from YAML configuration."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
root_str = str(ROOT)
if root_str not in sys.path:
    sys.path.insert(0, root_str)

from src.docking.gnina_runner import batch_run_gnina, load_gnina_config
from src.utils.logging import configure_cli_logging


def main() -> int:
    """Execute gnina over the configured ligand set."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        default="02_Docking/configs/gnina_boron.yaml",
        help="Path to the gnina boron workflow YAML config.",
    )
    parser.add_argument("--fail-fast", action="store_true", help="Stop on the first gnina failure.")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    args = parser.parse_args()

    configure_cli_logging(args.verbose)

    try:
        config = load_gnina_config(args.config)
        manifest = batch_run_gnina(args.config, fail_fast=args.fail_fast)
        csv_dir = Path(config.get("gnina", {}).get("csv_dir", "02_Docking/results/csv")).expanduser().resolve()
        manifest_path = csv_dir / "gnina_batch_manifest.csv"
        print(f"gnina batch completed: {len(manifest)} ligands processed")
        print(f"manifest: {manifest_path}")
        return 0
    except Exception as exc:
        print(f"gnina batch failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
