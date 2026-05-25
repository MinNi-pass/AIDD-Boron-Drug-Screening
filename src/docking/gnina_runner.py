"""Boron-aware gnina execution helpers for batch docking workflows.

This module keeps boron-containing ligands in the docking set and annotates
outputs with warnings so downstream ranking can treat CNN-derived scores as the
primary decision signals while still preserving empirical affinity terms.
"""

from __future__ import annotations

import logging
import re
import subprocess
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
import yaml

from src.docking.batch import find_tool

LOGGER = logging.getLogger("docking.gnina_runner")
SUPPORTED_LIGAND_SUFFIXES = (".sdf", ".mol2", ".pdbqt")
BORON_TEXT_PATTERN = re.compile(r"(^|[^A-Za-z])B([^A-Za-z]|$)")


def load_gnina_config(config_path: str | Path) -> dict[str, Any]:
    """Load the gnina workflow configuration from YAML."""
    path = Path(config_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"GNINA config does not exist: {path}")
    with path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}
    return config


def resolve_gnina_executable(executable: str) -> str:
    """Resolve the gnina executable from PATH or configured locations."""
    resolved = find_tool(executable)
    if not resolved:
        raise FileNotFoundError(
            f"Unable to resolve gnina executable '{executable}'. Ensure gnina is installed and on PATH."
        )
    return resolved


def iter_ligands(ligand_dir: str | Path) -> Iterable[Path]:
    """Yield supported ligand files from a directory."""
    root = Path(ligand_dir).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"Ligand directory does not exist: {root}")

    ligands = [
        path
        for path in sorted(root.iterdir())
        if path.is_file() and path.suffix.lower() in SUPPORTED_LIGAND_SUFFIXES
    ]
    if not ligands:
        raise FileNotFoundError(f"No supported ligand files found in {root}")
    return ligands


def read_text_payload(path: Path) -> str:
    """Read a ligand file as text with a permissive fallback decoder."""
    return path.read_text(encoding="utf-8", errors="ignore")


def detect_boron_ligand(ligand_path: str | Path) -> bool:
    """Heuristically detect whether a ligand file contains boron atoms."""
    path = Path(ligand_path)
    payload = read_text_payload(path)
    for line in payload.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("ATOM", "HETATM")):
            element = stripped.split()[-1]
            if element == "B":
                return True
        if BORON_TEXT_PATTERN.search(stripped):
            return True
    return False


def build_warning_field(is_boron_ligand: bool) -> str:
    """Build the warning field for downstream reporting and ranking."""
    warnings: list[str] = []
    if is_boron_ligand:
        warnings.extend(["boron_ligand", "possible_ood_risk"])
    return ";".join(warnings)


def build_gnina_command(
    gnina_exe: str,
    receptor: str,
    ligand: str,
    output_sdf: str,
    box_mode: str,
    autobox_ligand: str | None = None,
    center: tuple[float, float, float] | None = None,
    size: tuple[float, float, float] | None = None,
    cnn_scoring: str = "rescore",
    scoring: str = "vina",
    exhaustiveness: int = 16,
    num_modes: int = 9,
    cpu: int = 8,
    add_h: bool = False,
    custom_atoms_file: str | None = None,
) -> list[str]:
    """Construct one gnina command line for a ligand."""
    cmd = [
        gnina_exe,
        "-r", receptor,
        "-l", ligand,
        "--cnn_scoring", cnn_scoring,
        "--scoring", scoring,
        "--exhaustiveness", str(exhaustiveness),
        "--num_modes", str(num_modes),
        "--cpu", str(cpu),
        "-o", output_sdf,
    ]

    if box_mode == "autobox":
        if not autobox_ligand:
            raise ValueError("autobox mode requires a valid autobox_ligand path.")
        cmd.extend(["--autobox_ligand", autobox_ligand])
    elif box_mode == "center_size":
        if center is None or size is None:
            raise ValueError("center_size mode requires both center and size values.")
        cmd.extend(
            [
                "--center_x", str(center[0]),
                "--center_y", str(center[1]),
                "--center_z", str(center[2]),
                "--size_x", str(size[0]),
                "--size_y", str(size[1]),
                "--size_z", str(size[2]),
            ]
        )
    else:
        raise ValueError(f"Unsupported gnina box_mode: {box_mode}")

    if add_h:
        cmd.append("--addH")
    if custom_atoms_file:
        cmd.extend(["--custom_atoms", custom_atoms_file])
    return cmd


def run_one_ligand(command: list[str], log_file: Path) -> subprocess.CompletedProcess[str]:
    """Run gnina for one ligand and mirror stdout/stderr into a log file."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    log_file.write_text(
        "\n".join(
            [
                "$ " + " ".join(command),
                "--- STDOUT ---",
                completed.stdout,
                "--- STDERR ---",
                completed.stderr,
            ]
        ),
        encoding="utf-8",
    )
    return completed


def batch_run_gnina(config_path: str | Path, fail_fast: bool = False) -> pd.DataFrame:
    """Run gnina over all configured ligands and return a manifest dataframe."""
    config = load_gnina_config(config_path)
    gnina_cfg = config.get("gnina", {})
    boron_policy = config.get("boron_policy", {})

    gnina_exe = resolve_gnina_executable(str(gnina_cfg.get("executable", "gnina")))
    receptor = Path(str(gnina_cfg["receptor"])).expanduser().resolve()
    if not receptor.exists():
        raise FileNotFoundError(f"Receptor file does not exist: {receptor}")

    ligand_dir = Path(str(gnina_cfg["ligand_dir"])).expanduser().resolve()
    output_dir = Path(str(gnina_cfg["output_dir"])).expanduser().resolve()
    log_dir = Path(str(gnina_cfg["log_dir"])).expanduser().resolve()
    csv_dir = Path(str(gnina_cfg.get("csv_dir", output_dir.parent / "csv"))).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    csv_dir.mkdir(parents=True, exist_ok=True)

    box_mode = str(gnina_cfg.get("box_mode", "center_size"))
    autobox_ligand = str(gnina_cfg.get("autobox_ligand", "")).strip() or None
    resolved_autobox = None
    if autobox_ligand:
        resolved_autobox = str(Path(autobox_ligand).expanduser().resolve())
    center = tuple(float(v) for v in gnina_cfg.get("center", [0.0, 0.0, 0.0]))
    size = tuple(float(v) for v in gnina_cfg.get("size", [20.0, 20.0, 20.0]))
    custom_atoms_file = None
    if bool(gnina_cfg.get("use_custom_atoms", False)):
        custom_atoms = str(gnina_cfg.get("custom_atoms_file", "")).strip()
        if custom_atoms:
            custom_atoms_file = str(Path(custom_atoms).expanduser().resolve())

    manifest_rows: list[dict[str, Any]] = []
    for ligand_path in iter_ligands(ligand_dir):
        is_boron_ligand = detect_boron_ligand(ligand_path)
        if is_boron_ligand and not bool(boron_policy.get("allow_boron", True)):
            LOGGER.warning("Skipping boron ligand due to policy: %s", ligand_path)
            continue

        output_sdf = output_dir / f"{ligand_path.stem}.sdf"
        log_file = log_dir / f"{ligand_path.stem}.log"
        warning_field = build_warning_field(is_boron_ligand)
        command = build_gnina_command(
            gnina_exe=gnina_exe,
            receptor=str(receptor),
            ligand=str(ligand_path),
            output_sdf=str(output_sdf),
            box_mode=box_mode,
            autobox_ligand=resolved_autobox,
            center=center,
            size=size,
            cnn_scoring=str(gnina_cfg.get("cnn_scoring", "rescore")),
            scoring=str(gnina_cfg.get("scoring", "vina")),
            exhaustiveness=int(gnina_cfg.get("exhaustiveness", 16)),
            num_modes=int(gnina_cfg.get("num_modes", 9)),
            cpu=int(gnina_cfg.get("cpu", 8)),
            add_h=bool(gnina_cfg.get("addH", False)),
            custom_atoms_file=custom_atoms_file,
        )

        completed = run_one_ligand(command, log_file)
        status = "completed" if completed.returncode == 0 else "failed"
        manifest_rows.append(
            {
                "compound_id": ligand_path.stem,
                "ligand_name": ligand_path.stem,
                "ligand_file": str(ligand_path),
                "output_sdf": str(output_sdf),
                "log_file": str(log_file),
                "warning": warning_field,
                "is_boron_ligand": is_boron_ligand,
                "returncode": int(completed.returncode),
                "status": status,
            }
        )

        if completed.returncode != 0:
            LOGGER.warning("gnina failed for %s with return code %s", ligand_path.name, completed.returncode)
            if fail_fast:
                raise RuntimeError(f"gnina failed for {ligand_path} with return code {completed.returncode}")
        else:
            LOGGER.info("gnina completed for %s", ligand_path.name)

    manifest = pd.DataFrame(manifest_rows)
    manifest_path = csv_dir / "gnina_batch_manifest.csv"
    manifest.to_csv(manifest_path, index=False)
    LOGGER.info("Saved gnina manifest to %s", manifest_path)
    return manifest
