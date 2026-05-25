"""Batch docking launcher for AutoDock Vina or GNINA."""

from __future__ import annotations

import argparse
import logging
import os
import re
import shutil
import subprocess
import sysconfig
import tempfile
from pathlib import Path

import pandas as pd

from src.utils.logging import configure_cli_logging

LOGGER = logging.getLogger("docking.batch")
SUPPORTED_LIGAND_SUFFIXES = {".sdf", ".mol2", ".mol", ".pdb", ".pdbqt"}
SUPPORTED_RECEPTOR_SUFFIXES = {".pdb", ".pdbqt"}


def candidate_tool_paths(tool_name: str) -> list[Path]:
    """Build candidate paths for tools outside the current PATH."""
    candidates: list[Path] = []
    names = [tool_name]
    if not tool_name.lower().endswith(".exe"):
        names.append(f"{tool_name}.exe")

    scripts_dir = Path(sysconfig.get_path("scripts"))
    local_tools = Path(__file__).resolve().parents[2] / "tools"

    for base_dir in (scripts_dir, local_tools):
        for name in names:
            candidates.append(base_dir / name)
    return candidates


def known_mgltools_homes() -> list[Path]:
    """Return likely MGLTools installation roots.

    TODO: Move site-specific installation discovery into configuration once the
    environment management layout is standardized across machines.
    """
    candidates: list[Path] = []
    env_home = os.environ.get("MGLTOOLS_HOME")
    if env_home:
        candidates.append(Path(env_home))

    candidates.extend(
        [
            Path(r"E:\Software\AIDD\Mgltools"),
            Path(r"E:\Software\AIDD\mgltools"),
            Path(r"C:\Program Files\MGLTools-1.5.7"),
            Path(r"C:\Program Files (x86)\MGLTools-1.5.7"),
        ]
    )

    existing: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        resolved = str(candidate)
        if resolved in seen:
            continue
        seen.add(resolved)
        if candidate.exists():
            existing.append(candidate)
    return existing


def find_mgltools_script(script_name: str) -> tuple[str, str] | None:
    """Resolve an AutoDockTools utility plus the matching MGLTools Python."""
    for home in known_mgltools_homes():
        python_path = home / "python.exe"
        script_path = home / "Lib" / "site-packages" / "AutoDockTools" / "Utilities24" / script_name
        if python_path.exists() and script_path.exists():
            return str(python_path), str(script_path)
    return None


def find_tool(*tool_names: str) -> str | None:
    """Resolve a tool from PATH, the current env scripts dir, or local tools."""
    for tool_name in tool_names:
        located = shutil.which(tool_name)
        if located:
            return located

        for candidate in candidate_tool_paths(tool_name):
            if candidate.exists():
                return str(candidate)
    return None


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a subprocess and raise a detailed error on failure."""
    LOGGER.debug("Running command: %s", " ".join(command))
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(
            f"Command failed ({completed.returncode}): {' '.join(command)}\n"
            f"stdout:\n{completed.stdout}\n"
            f"stderr:\n{completed.stderr}"
        )
    return completed


def resolve_engine(engine: str) -> str:
    """Select an available docking engine."""
    if engine in {"vina", "gnina"}:
        binary = find_tool(engine)
        if not binary:
            raise FileNotFoundError(f"Requested docking engine not found: {engine}")
        return binary

    for candidate in ("gnina", "vina"):
        binary = find_tool(candidate)
        if binary:
            return binary
    raise FileNotFoundError("Neither gnina nor vina is available in PATH or the active environment.")


def prepare_ligand(input_path: Path, output_path: Path) -> Path:
    """Convert a ligand into PDBQT using the first available preparation tool."""
    if input_path.suffix.lower() == ".pdbqt":
        return input_path

    prepare_binary = find_tool("mk_prepare_ligand", "mk_prepare_ligand.py")
    if prepare_binary:
        run_command([prepare_binary, "-i", str(input_path), "-o", str(output_path)])
        return output_path

    mgltools_prepare = find_mgltools_script("prepare_ligand4.py")
    if mgltools_prepare:
        python_binary, script_path = mgltools_prepare
        run_command([python_binary, script_path, "-l", str(input_path), "-o", str(output_path)])
        return output_path

    prepare_binary = find_tool("obabel")
    if prepare_binary:
        run_command([prepare_binary, str(input_path), "-O", str(output_path), "--gen3d"])
        return output_path

    raise FileNotFoundError(
        "No ligand preparation tool found. Install Meeko, MGLTools, or Open Babel."
    )


def prepare_receptor(input_path: Path, output_path: Path) -> Path:
    """Convert a receptor into PDBQT when a PDB input is provided."""
    suffix = input_path.suffix.lower()
    if suffix == ".pdbqt":
        return input_path
    if suffix != ".pdb":
        raise ValueError(
            f"Unsupported receptor format: {input_path.suffix}. Expected .pdb or .pdbqt."
        )

    mgltools_prepare = find_mgltools_script("prepare_receptor4.py")
    if mgltools_prepare:
        python_binary, script_path = mgltools_prepare
        run_command(
            [
                python_binary,
                script_path,
                "-r",
                str(input_path),
                "-o",
                str(output_path),
                "-A",
                "hydrogens",
            ]
        )
        return output_path

    prepare_binary = find_tool("obabel")
    if prepare_binary:
        run_command([prepare_binary, str(input_path), "-O", str(output_path)])
        return output_path

    raise FileNotFoundError(
        "No receptor preparation tool found. Install MGLTools with prepare_receptor4.py, "
        "or Open Babel, or provide a receptor PDBQT file."
    )


def parse_score(raw_output: str) -> float:
    """Extract the best docking score from vina or gnina output."""
    rank_line_match = re.search(r"^\s*1\s+(-?\d+\.\d+)", raw_output, flags=re.MULTILINE)
    if rank_line_match:
        return float(rank_line_match.group(1))

    affinity_match = re.search(r"Affinity:\s*(-?\d+\.\d+)", raw_output)
    if affinity_match:
        return float(affinity_match.group(1))

    raise ValueError("Unable to parse docking score from engine output.")


def run_docking(
    engine_binary: str,
    receptor_path: Path,
    ligand_path: Path,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    output_pose: Path,
) -> float:
    """Dock a single ligand and return the best score."""
    command = [
        engine_binary,
        "--receptor",
        str(receptor_path),
        "--ligand",
        str(ligand_path),
        "--center_x",
        str(center[0]),
        "--center_y",
        str(center[1]),
        "--center_z",
        str(center[2]),
        "--size_x",
        str(size[0]),
        "--size_y",
        str(size[1]),
        "--size_z",
        str(size[2]),
        "--out",
        str(output_pose),
    ]
    completed = run_command(command)
    score_source = "\n".join([completed.stdout, completed.stderr])
    return parse_score(score_source)


def collect_ligands(ligand_dir: Path) -> list[Path]:
    """Return all supported ligand files in a directory tree."""
    ligands = sorted(
        path
        for path in ligand_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_LIGAND_SUFFIXES
    )
    if not ligands:
        raise FileNotFoundError(f"No supported ligand files found in {ligand_dir}")
    return ligands


def batch_dock(
    receptor_path: Path,
    ligand_dir: Path,
    engine: str,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    top_k: int,
) -> pd.DataFrame:
    """Run docking for all ligands and return the top-ranked results."""
    if receptor_path.suffix.lower() not in SUPPORTED_RECEPTOR_SUFFIXES:
        raise ValueError("Receptor must be provided as a .pdb or .pdbqt file.")

    engine_binary = resolve_engine(engine)
    ligands = collect_ligands(ligand_dir)
    results: list[dict[str, object]] = []

    temp_parent = (Path.cwd() / "logs" / "tmp").resolve()
    temp_parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="docking_batch_", dir=str(temp_parent)) as temp_dir:
        temp_root = Path(temp_dir)
        prepared_receptor = prepare_receptor(receptor_path, temp_root / f"{receptor_path.stem}.pdbqt")
        for ligand in ligands:
            try:
                prepared = prepare_ligand(ligand, temp_root / f"{ligand.stem}.pdbqt")
                pose_output = temp_root / f"{ligand.stem}_pose.pdbqt"
                score = run_docking(
                    engine_binary=engine_binary,
                    receptor_path=prepared_receptor,
                    ligand_path=prepared,
                    center=center,
                    size=size,
                    output_pose=pose_output,
                )
                results.append(
                    {
                        "ligand_name": ligand.stem,
                        "ligand_file": str(ligand.resolve()),
                        "engine": Path(engine_binary).name,
                        "docking_score": score,
                    }
                )
                LOGGER.info("Docked %s | score=%.3f", ligand.name, score)
            except Exception as exc:
                LOGGER.warning("Docking failed for %s: %s", ligand, exc)

    if not results:
        raise RuntimeError("All docking jobs failed; no results were produced.")

    ranked = pd.DataFrame(results).sort_values(by="docking_score", ascending=True).head(top_k)
    ranked.insert(0, "rank", range(1, len(ranked) + 1))
    return ranked


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI parser."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--receptor",
        required=True,
        help="Receptor file in PDBQT format, or PDB format for automatic preparation.",
    )
    parser.add_argument("--ligands", required=True, help="Directory containing ligand files.")
    parser.add_argument(
        "--engine",
        default="auto",
        choices=["auto", "vina", "gnina"],
        help="Docking engine to use.",
    )
    parser.add_argument("--center", nargs=3, type=float, required=True, metavar=("X", "Y", "Z"))
    parser.add_argument(
        "--size",
        nargs=3,
        type=float,
        required=True,
        metavar=("SX", "SY", "SZ"),
    )
    parser.add_argument("--top-k", type=int, default=100, help="Number of top ligands to export.")
    parser.add_argument(
        "--output",
        default="docking_results.csv",
        help="Output CSV path. Defaults to docking_results.csv",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def main() -> int:
    """Command-line entry point for batch docking."""
    parser = build_parser()
    args = parser.parse_args()
    configure_cli_logging(args.verbose)

    try:
        receptor_path = Path(args.receptor).expanduser().resolve()
        ligand_dir = Path(args.ligands).expanduser().resolve()
        output_path = Path(args.output).expanduser().resolve()

        if not receptor_path.exists():
            raise FileNotFoundError(f"Receptor file does not exist: {receptor_path}")
        if not ligand_dir.exists():
            raise FileNotFoundError(f"Ligand directory does not exist: {ligand_dir}")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        results = batch_dock(
            receptor_path=receptor_path,
            ligand_dir=ligand_dir,
            engine=args.engine,
            center=tuple(args.center),
            size=tuple(args.size),
            top_k=args.top_k,
        )
        results.to_csv(output_path, index=False)
        LOGGER.info("Saved docking results for %s ligands to %s", len(results), output_path)
        return 0
    except Exception as exc:
        LOGGER.exception("Batch docking failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
