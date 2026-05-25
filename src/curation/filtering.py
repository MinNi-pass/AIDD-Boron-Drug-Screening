"""Filtering utilities and CLI for boron-focused screening rules."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from src.utils.logging import configure_cli_logging

LOGGER = logging.getLogger("curation.filtering")
REQUIRED_COLUMNS = {"MW", "LogP", "boron_atom_count"}


def molecule_passes_filters(descriptor_row: dict[str, float]) -> bool:
    """Apply medicinal chemistry filters plus the boron-presence rule."""
    return (
        200.0 <= descriptor_row["MW"] <= 500.0
        and descriptor_row["LogP"] < 5.0
        and descriptor_row["boron_atom_count"] >= 1
    )


def filter_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Filter a preprocessed dataframe using the default boron rules."""
    missing = REQUIRED_COLUMNS.difference(frame.columns)
    if missing:
        raise ValueError(f"Input CSV is missing required columns: {', '.join(sorted(missing))}")

    filtered = frame[frame.apply(lambda row: molecule_passes_filters(row.to_dict()), axis=1)].copy()
    if filtered.empty:
        raise ValueError("No molecules passed the filter rules.")
    return filtered


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI parser."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Input preprocessed CSV.")
    parser.add_argument(
        "--output",
        default="cleaned_dataset.csv",
        help="Output CSV path. Defaults to cleaned_dataset.csv",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def filter_dataset(input_path: Path, output_path: Path) -> int:
    """Filter dataset rows and write the cleaned CSV."""
    frame = pd.read_csv(input_path)
    filtered = filter_frame(frame)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    filtered.to_csv(output_path, index=False)
    LOGGER.info("Filtered %s rows -> %s", len(filtered), output_path)
    return 0


def main() -> int:
    """Entry point for the molecular filter."""
    parser = build_parser()
    args = parser.parse_args()
    configure_cli_logging(args.verbose)

    try:
        input_path = Path(args.input).expanduser().resolve()
        output_path = Path(args.output).expanduser().resolve()
        if not input_path.exists():
            raise FileNotFoundError(f"Input CSV does not exist: {input_path}")
        return filter_dataset(input_path, output_path)
    except Exception as exc:
        LOGGER.exception("Molecular filter failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
