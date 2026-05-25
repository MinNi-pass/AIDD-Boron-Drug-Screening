"""Legacy compatibility wrapper for preprocessing and descriptor generation."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from src.chemistry.standardization import (
    BORON_ATOMIC_NUM,
    compute_descriptors,
    contains_boron,
    count_boron_atoms,
    standardize_molecule,
)
from src.curation.filtering import molecule_passes_filters
from src.data.readers import (
    SMILES_COLUMNS,
    choose_smiles_column,
    iter_csv_records,
    iter_input_records,
    iter_sdf_records,
    normalize_metadata_value,
)
from src.utils.logging import configure_cli_logging

LOGGER = logging.getLogger("data_prep")


def process_inputs(paths: list[Path]) -> pd.DataFrame:
    """Build a filtered dataframe from all input molecule files."""
    from rdkit import Chem

    processed_rows: list[dict[str, object]] = []

    for record in iter_input_records(paths):
        try:
            standardized = standardize_molecule(record["mol"])
            smiles = Chem.MolToSmiles(standardized, canonical=True)
            descriptors = compute_descriptors(standardized)
        except Exception as exc:  # pragma: no cover
            LOGGER.exception("Failed to process %s: %s", record["record_id"], exc)
            continue

        row = {
            "compound_id": record["record_id"],
            "source_file": record["source_file"],
            "smiles": smiles,
            **descriptors,
        }

        if molecule_passes_filters(descriptors):
            processed_rows.append(row)
        else:
            LOGGER.debug("Filtered out %s due to descriptor rules", record["record_id"])

    if not processed_rows:
        raise ValueError("No molecules passed preprocessing and filtering.")

    return pd.DataFrame(processed_rows).sort_values(
        by=["boron_atom_count", "MW"], ascending=[False, True]
    )


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line interface parser."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", nargs="+", required=True, help="One or more SDF/CSV inputs.")
    parser.add_argument(
        "--output",
        default="cleaned_dataset.csv",
        help="Output CSV path. Defaults to cleaned_dataset.csv",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def main() -> int:
    """Run the preprocessing pipeline."""
    parser = build_parser()
    args = parser.parse_args()
    configure_cli_logging(args.verbose)

    try:
        input_paths = [Path(item).expanduser().resolve() for item in args.input]
        for path in input_paths:
            if not path.exists():
                raise FileNotFoundError(f"Input path does not exist: {path}")

        output_path = Path(args.output).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cleaned = process_inputs(input_paths)
        cleaned.to_csv(output_path, index=False)
        LOGGER.info("Wrote %s filtered molecules to %s", len(cleaned), output_path)
        return 0
    except Exception as exc:
        LOGGER.exception("Data preparation failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
