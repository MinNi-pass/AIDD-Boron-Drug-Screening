"""Data preparation pipeline for boron-focused molecular screening.

This script ingests one or more SDF/CSV files, standardizes molecules with
RDKit, computes a small descriptor panel, and filters compounds with
drug-likeness plus boron-presence rules.

Core behaviors:
1. Read molecules from SDF files or SMILES-bearing CSV files.
2. Standardize molecules while preserving boron chemistry by avoiding
   aggressive charge normalization on boron-containing structures.
3. Compute MW, LogP, TPSA, and boron atom count.
4. Filter compounds with:
   - 200 <= MW <= 500
   - LogP < 5
   - boron atom count >= 1
5. Write a cleaned dataset to CSV.

Example:
    python src/data_prep.py --input 00_Data/raw/library.sdf --output cleaned_dataset.csv
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
from rdkit import Chem
from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors

LOGGER = logging.getLogger("data_prep")
BORON_ATOMIC_NUM = 5
SMILES_COLUMNS = ("smiles", "SMILES", "canonical_smiles", "mol_smiles")

try:
    from rdkit.Chem.MolStandardize import rdMolStandardize
except ImportError:  # pragma: no cover
    rdMolStandardize = None


def configure_logging(verbose: bool) -> None:
    """Configure root logging for command-line execution."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def contains_boron(mol: Chem.Mol) -> bool:
    """Return True when a molecule contains at least one boron atom."""
    return any(atom.GetAtomicNum() == BORON_ATOMIC_NUM for atom in mol.GetAtoms())


def standardize_molecule(mol: Chem.Mol) -> Chem.Mol:
    """Standardize a molecule while preserving boron-specific chemistry."""
    working_mol = Chem.Mol(mol)
    Chem.SanitizeMol(working_mol)
    working_mol = Chem.RemoveHs(working_mol)

    if rdMolStandardize is None:
        Chem.AssignStereochemistry(working_mol, cleanIt=True, force=True)
        return working_mol

    cleanup = rdMolStandardize.Cleanup(working_mol)
    cleanup = rdMolStandardize.LargestFragmentChooser().choose(cleanup)

    if contains_boron(cleanup):
        Chem.AssignStereochemistry(cleanup, cleanIt=True, force=True)
        return cleanup

    normalized = rdMolStandardize.Normalize(cleanup)
    normalized = rdMolStandardize.Reionize(normalized)
    normalized = rdMolStandardize.Uncharger().uncharge(normalized)
    Chem.AssignStereochemistry(normalized, cleanIt=True, force=True)
    return normalized


def count_boron_atoms(mol: Chem.Mol) -> int:
    """Count boron atoms in a molecule."""
    return sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() == BORON_ATOMIC_NUM)


def compute_descriptors(mol: Chem.Mol) -> dict[str, float]:
    """Compute the descriptor panel required by the screening workflow."""
    return {
        "MW": round(Descriptors.MolWt(mol), 4),
        "LogP": round(Crippen.MolLogP(mol), 4),
        "TPSA": round(rdMolDescriptors.CalcTPSA(mol), 4),
        "boron_atom_count": count_boron_atoms(mol),
    }


def molecule_passes_filters(descriptor_row: dict[str, float]) -> bool:
    """Apply medicinal chemistry filters plus the boron-presence rule."""
    return (
        200.0 <= descriptor_row["MW"] <= 500.0
        and descriptor_row["LogP"] < 5.0
        and descriptor_row["boron_atom_count"] >= 1
    )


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


def process_inputs(paths: list[Path]) -> pd.DataFrame:
    """Build a filtered dataframe from all input molecule files."""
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
    configure_logging(args.verbose)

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
