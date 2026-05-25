"""Check manually drawn ChemDraw ligand exports for Zhang 2024 reproduction.

The script expects ChemDraw CDX files and exported MOL files for ligands 7, 10,
and 11 in the isolated reproduction folder. It performs lightweight structural
checks, records element counts and charge annotations, and converts readable
MOL files to SDF with OpenBabel when available.
"""

from __future__ import annotations

import csv
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CDX_DIR = ROOT / "data" / "raw" / "ligands" / "chemdraw"
MOL_DIR = ROOT / "data" / "interim" / "ligands_mol"
SDF_DIR = ROOT / "data" / "interim" / "ligands_sdf"
AUDIT_DIR = ROOT / "audit"
REPORT = AUDIT_DIR / "chemdraw_ligand_check_report.csv"
OPENBABEL = Path(r"E:\Software\AIDD\Mgltools\OpenBabel-2.3.2\obabel.exe")


@dataclass(frozen=True)
class LigandSpec:
    ligand_id: int
    short_name: str
    cdx_name: str
    mol_name: str
    expected_min_boron: int
    expected_charge_note: str


LIGANDS = [
    LigandSpec(7, "CbTA", "ligand_7_CbTA.cdx", "ligand_7_CbTA.mol", 1, "neutral or paper schematic dependent"),
    LigandSpec(10, "CTABC", "ligand_10_CTABC.cdx", "ligand_10_CTABC.mol", 1, "check B/F/N/O valence and formal charges"),
    LigandSpec(11, "FBY", "ligand_11_FBY.cdx", "ligand_11_FBY.mol", 1, "zwitterion expected: H3N+ and BF3-"),
]


def parse_v2000_mol(path: Path) -> dict[str, object]:
    """Return atom and charge summary for a V2000-style MOL file."""
    text = path.read_text(errors="replace").splitlines()
    if len(text) < 4:
        return {"readable": False, "error": "MOL file has fewer than 4 lines"}

    counts = text[3]
    try:
        atom_count = int(counts[0:3])
        bond_count = int(counts[3:6])
    except ValueError:
        return {"readable": False, "error": "Cannot parse V2000 counts line"}

    elements: dict[str, int] = {}
    atom_lines = text[4 : 4 + atom_count]
    for line in atom_lines:
        if len(line) < 34:
            continue
        element = line[31:34].strip()
        if element:
            elements[element] = elements.get(element, 0) + 1

    charge_lines = [line.strip() for line in text if line.startswith("M  CHG")]
    return {
        "readable": True,
        "atom_count": atom_count,
        "bond_count": bond_count,
        "elements": elements,
        "boron_count": elements.get("B", 0),
        "charge_lines": "; ".join(charge_lines),
        "error": "",
    }


def run_obabel(mol_path: Path, sdf_path: Path) -> tuple[str, str]:
    """Convert MOL to SDF with OpenBabel if the executable exists."""
    if not OPENBABEL.exists():
        return "skipped", f"OpenBabel not found at {OPENBABEL}"

    cmd = [str(OPENBABEL), "-imol", str(mol_path), "-osdf", "-O", str(sdf_path)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    message = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode == 0 and sdf_path.exists() and sdf_path.stat().st_size > 0:
        return "converted", message
    return "failed", message


def main() -> int:
    SDF_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, object]] = []
    for spec in LIGANDS:
        cdx_path = CDX_DIR / spec.cdx_name
        mol_path = MOL_DIR / spec.mol_name
        sdf_path = SDF_DIR / spec.mol_name.replace(".mol", ".sdf")

        row: dict[str, object] = {
            "ligand_id": spec.ligand_id,
            "short_name": spec.short_name,
            "cdx_path": str(cdx_path.relative_to(ROOT)),
            "cdx_exists": cdx_path.exists(),
            "mol_path": str(mol_path.relative_to(ROOT)),
            "mol_exists": mol_path.exists(),
            "expected_min_boron": spec.expected_min_boron,
            "expected_charge_note": spec.expected_charge_note,
            "mol_readable": False,
            "atom_count": "",
            "bond_count": "",
            "boron_count": "",
            "elements": "",
            "charge_lines": "",
            "sdf_path": str(sdf_path.relative_to(ROOT)),
            "sdf_status": "not_attempted",
            "notes": "",
        }

        if mol_path.exists():
            summary = parse_v2000_mol(mol_path)
            row["mol_readable"] = summary.get("readable", False)
            row["atom_count"] = summary.get("atom_count", "")
            row["bond_count"] = summary.get("bond_count", "")
            row["boron_count"] = summary.get("boron_count", "")
            row["elements"] = repr(summary.get("elements", ""))
            row["charge_lines"] = summary.get("charge_lines", "")
            row["notes"] = summary.get("error", "")

            if summary.get("readable"):
                sdf_status, sdf_message = run_obabel(mol_path, sdf_path)
                row["sdf_status"] = sdf_status
                if sdf_message:
                    clean_message = re.sub(r"\s+", " ", sdf_message)
                    row["notes"] = (str(row["notes"]) + " " + clean_message).strip()

        rows.append(row)

    with REPORT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {REPORT}")
    missing = [row for row in rows if not row["cdx_exists"] or not row["mol_exists"]]
    if missing:
        print("Missing ChemDraw/CDX or MOL exports:")
        for row in missing:
            print(f"- ligand {row['ligand_id']} {row['short_name']}: cdx={row['cdx_exists']} mol={row['mol_exists']}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
