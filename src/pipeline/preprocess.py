"""Preprocess raw molecule inputs into descriptor-bearing screening tables."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd
from rdkit import Chem

from src.chemistry.standardization import compute_descriptors, standardize_molecule
from src.data.readers import SMILES_COLUMNS, iter_input_records

LOGGER = logging.getLogger("pipeline.preprocess")
RESERVED_PREPROCESS_COLUMNS = {
    "compound_id",
    "source_file",
    *SMILES_COLUMNS,
    "MW",
    "LogP",
    "TPSA",
    "boron_atom_count",
}


def extract_record_metadata(record: dict[str, Any]) -> dict[str, Any]:
    """Return non-structural metadata preserved from the raw inputs."""
    metadata = record.get("metadata", {})
    if not isinstance(metadata, dict):
        return {}
    return {
        str(key): value
        for key, value in metadata.items()
        if value is not None and str(key) not in RESERVED_PREPROCESS_COLUMNS
    }


def preprocess_records(input_paths: list[Path]) -> pd.DataFrame:
    """Generate an unfiltered descriptor table from raw inputs."""
    rows: list[dict[str, Any]] = []
    for record in iter_input_records(input_paths):
        try:
            standardized = standardize_molecule(record["mol"])
            if standardized.GetNumAtoms() == 0:
                raise ValueError("Empty molecule after standardization.")
            descriptor_row = compute_descriptors(standardized)
            metadata = extract_record_metadata(record)
            rows.append(
                {
                    "compound_id": record["record_id"],
                    "source_file": record["source_file"],
                    "smiles": Chem.MolToSmiles(standardized, canonical=True),
                    **metadata,
                    **descriptor_row,
                }
            )
        except Exception as exc:
            LOGGER.warning("Failed to preprocess %s: %s", record.get("record_id"), exc)
    if not rows:
        raise ValueError("No valid molecules were produced during preprocessing.")
    return pd.DataFrame(rows)


def run_preprocess_step(input_paths: list[Path], output_dir: Path) -> Path:
    """Execute preprocess and write the intermediate CSV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "preprocessed_dataset.csv"
    frame = preprocess_records(input_paths)
    frame.to_csv(output_path, index=False)
    LOGGER.info("Preprocess completed: %s rows written to %s", len(frame), output_path)
    return output_path
