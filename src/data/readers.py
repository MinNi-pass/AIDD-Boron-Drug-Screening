"""Readers for SDF and CSV molecule sources with metadata preservation."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

LOGGER = logging.getLogger("data.readers")
SMILES_COLUMNS = ("smiles", "SMILES", "canonical_smiles", "mol_smiles")


def choose_smiles_column(frame: pd.DataFrame) -> str:
    """Pick the first supported SMILES column or raise a clear error."""
    for column in SMILES_COLUMNS:
        if column in frame.columns:
            return column
    raise ValueError(
        f"CSV input must contain one of the SMILES columns: {', '.join(SMILES_COLUMNS)}"
    )


def normalize_metadata_value(value: Any) -> Any | None:
    """Convert dataframe or SDF metadata into CSV-safe scalar values."""
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    if isinstance(value, (bool, int, float)):
        return value
    return str(value)


def iter_sdf_records(path: Path) -> Iterable[dict[str, object]]:
    """Yield molecule records from an SDF file."""
    from rdkit import Chem

    supplier = Chem.SDMolSupplier(str(path), removeHs=False)
    if supplier is None:
        raise ValueError(f"Unable to read SDF file: {path}")

    for index, mol in enumerate(supplier):
        if mol is None:
            LOGGER.warning("Skipping unreadable SDF record %s in %s", index, path)
            continue
        compound_id = mol.GetProp("_Name") if mol.HasProp("_Name") else f"{path.stem}_{index}"
        metadata = {
            key: normalized
            for key in mol.GetPropNames()
            if (normalized := normalize_metadata_value(mol.GetProp(key))) is not None
        }
        yield {"record_id": compound_id, "source_file": path.name, "mol": mol, "metadata": metadata}


def iter_csv_records(path: Path) -> Iterable[dict[str, object]]:
    """Yield molecule records from a SMILES-bearing CSV file."""
    from rdkit import Chem

    frame = pd.read_csv(path)
    smiles_column = choose_smiles_column(frame)
    id_column = "compound_id" if "compound_id" in frame.columns else None

    for index, row in frame.iterrows():
        smiles = str(row[smiles_column]).strip()
        if not smiles or smiles.lower() == "nan":
            LOGGER.warning("Skipping empty SMILES at row %s in %s", index, path)
            continue

        mol = Chem.MolFromSmiles(smiles, sanitize=False)
        if mol is None:
            LOGGER.warning("Skipping invalid SMILES at row %s in %s: %s", index, path, smiles)
            continue

        compound_id = row[id_column] if id_column else f"{path.stem}_{index}"
        metadata = {
            key: normalized
            for key, value in row.to_dict().items()
            if (normalized := normalize_metadata_value(value)) is not None
        }
        yield {"record_id": compound_id, "source_file": path.name, "mol": mol, "metadata": metadata}


def iter_input_records(paths: list[Path]) -> Iterable[dict[str, object]]:
    """Iterate over supported molecules from all input files."""
    for path in paths:
        suffix = path.suffix.lower()
        if suffix == ".sdf":
            yield from iter_sdf_records(path)
        elif suffix == ".csv":
            yield from iter_csv_records(path)
        else:
            LOGGER.warning("Unsupported file type skipped: %s", path)
