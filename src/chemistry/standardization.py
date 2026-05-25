"""Boron-aware molecule standardization and descriptor utilities."""

from __future__ import annotations

from rdkit import Chem
from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors

BORON_ATOMIC_NUM = 5

try:
    from rdkit.Chem.MolStandardize import rdMolStandardize
except ImportError:  # pragma: no cover
    rdMolStandardize = None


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
