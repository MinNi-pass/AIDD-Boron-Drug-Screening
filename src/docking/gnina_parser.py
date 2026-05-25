"""Parse gnina SDF outputs into flat tabular docking records.

This parser avoids adding new dependencies by reading SDF properties directly.
It is designed for lightweight result extraction and downstream ranking.
"""

from __future__ import annotations

import gzip
import logging
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from src.docking.gnina_runner import build_warning_field, detect_boron_ligand

LOGGER = logging.getLogger("docking.gnina_parser")
PROPERTY_ALIASES = {
    "cnnscore": "cnn_score",
    "cnn_score": "cnn_score",
    "cnnaffinity": "cnn_affinity",
    "cnn_affinity": "cnn_affinity",
    "minimizedaffinity": "minimized_affinity",
    "minimized_affinity": "minimized_affinity",
}
NUMERIC_COLUMNS = {"cnn_score", "cnn_affinity", "minimized_affinity"}


def open_text_file(path: Path) -> str:
    """Read a text or gzipped text file."""
    if path.suffix.lower() == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as handle:
            return handle.read()
    return path.read_text(encoding="utf-8", errors="ignore")


def normalize_property_name(name: str) -> str:
    """Normalize a gnina property name into a stable output column."""
    key = name.strip().lower().replace(" ", "")
    return PROPERTY_ALIASES.get(key, name.strip())


def iter_sdf_blocks(payload: str) -> Iterable[str]:
    """Yield non-empty SDF record blocks."""
    for block in payload.split("$$$$"):
        if block.strip():
            yield block


def parse_sdf_block(block: str, source_path: Path, pose_index: int) -> dict[str, Any]:
    """Parse one SDF block into a flat record."""
    lines = block.splitlines()
    title = lines[0].strip() if lines else source_path.stem
    record: dict[str, Any] = {
        "compound_id": title or source_path.stem,
        "ligand_name": source_path.stem,
        "pose_index": pose_index,
        "source_sdf": str(source_path),
        "warning": build_warning_field(detect_boron_ligand(source_path)),
    }

    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        if line.startswith("> <") and line.endswith(">"):
            prop_name = normalize_property_name(line[3:-1])
            idx += 1
            value_lines: list[str] = []
            while idx < len(lines) and lines[idx].strip() != "":
                value_lines.append(lines[idx].strip())
                idx += 1
            record[prop_name] = " ".join(value_lines).strip()
        idx += 1

    for column in NUMERIC_COLUMNS:
        if column in record:
            record[column] = pd.to_numeric(record[column], errors="coerce")
    return record


def parse_gnina_sdf(sdf_path: str | Path) -> pd.DataFrame:
    """Parse one gnina SDF output file into a dataframe."""
    path = Path(sdf_path).expanduser().resolve()
    payload = open_text_file(path)
    rows = [parse_sdf_block(block, path, pose_index=i) for i, block in enumerate(iter_sdf_blocks(payload), start=1)]
    if not rows:
        raise ValueError(f"No pose records found in gnina SDF: {path}")
    return pd.DataFrame(rows)


def parse_gnina_directory(sdf_dir: str | Path) -> pd.DataFrame:
    """Parse all gnina SDF outputs from a directory."""
    root = Path(sdf_dir).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"gnina SDF directory does not exist: {root}")

    frames: list[pd.DataFrame] = []
    for path in sorted(root.glob("*.sdf")):
        frames.append(parse_gnina_sdf(path))
    for path in sorted(root.glob("*.sdf.gz")):
        frames.append(parse_gnina_sdf(path))

    if not frames:
        raise FileNotFoundError(f"No gnina SDF outputs found in {root}")
    return pd.concat(frames, ignore_index=True)
