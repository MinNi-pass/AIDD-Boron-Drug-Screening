"""Unified execution entrypoint for the AIDD boron screening workflow.

The pipeline orchestrates five steps:
1. preprocess: read raw SDF/CSV inputs, standardize molecules, compute descriptors.
2. filter: apply medicinal chemistry plus boron filters.
3. train: train the GNN regressor on the filtered dataset.
4. dock: run batch docking with GNINA or Vina.
5. analyze: generate a boron-focused safety report.

Pipeline state is persisted in logs/pipeline_state.json so failed runs can be
resumed with --resume.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"

# Keep local project modules importable when this entrypoint is run directly.
for import_root in (PROJECT_ROOT, SRC_ROOT):
    import_root_str = str(import_root)
    if import_root_str not in sys.path:
        sys.path.insert(0, import_root_str)

from boron_analyzer import analyze_frame
from docking_batch import batch_dock, find_tool

LOGGER = logging.getLogger("run_pipeline")
PIPELINE_STEPS = ["preprocess", "filter", "train", "dock", "analyze"]
DEFAULT_STATE_FILE = Path("logs/pipeline_state.json")
SMILES_COLUMNS = ("smiles", "SMILES", "canonical_smiles", "mol_smiles")
RESERVED_PREPROCESS_COLUMNS = {
    "compound_id",
    "source_file",
    *SMILES_COLUMNS,
    "MW",
    "LogP",
    "TPSA",
    "boron_atom_count",
}


def configure_logging(verbose: bool) -> Path:
    """Configure console and file logging for a pipeline run."""
    log_dir = Path("logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"pipeline_{datetime.now().strftime('%Y%m%d')}.log"

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    root_logger.addHandler(stream_handler)

    return log_path


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI parser."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        nargs="+",
        default=[],
        help="Raw molecular input files for preprocess, or a ligand directory for dock when not set in config.",
    )
    parser.add_argument(
        "--output",
        default="08_Reports/pipeline_runs/default",
        help="Output directory for pipeline artifacts.",
    )
    parser.add_argument(
        "--step",
        default="all",
        choices=["all", *PIPELINE_STEPS],
        help="Run the full pipeline or a single step.",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Pipeline configuration YAML path.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from the saved state in logs/pipeline_state.json.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def load_config(config_path: Path) -> dict[str, Any]:
    """Load YAML configuration if it exists."""
    if not config_path.exists():
        raise FileNotFoundError(f"Config file does not exist: {config_path}")
    with config_path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_state(state_path: Path) -> dict[str, Any]:
    """Load persisted pipeline state when available."""
    if state_path.exists():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {"steps": {}, "artifacts": {}, "updated_at": None}


def save_state(state_path: Path, state: dict[str, Any]) -> None:
    """Persist pipeline state to disk."""
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = datetime.utcnow().isoformat() + "Z"
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def mark_step_state(
    state: dict[str, Any],
    step: str,
    status: str,
    started_at: str,
    ended_at: str,
    duration_seconds: float,
    message: str = "",
) -> None:
    """Record the latest status for a pipeline step."""
    state.setdefault("steps", {})[step] = {
        "status": status,
        "started_at": started_at,
        "ended_at": ended_at,
        "duration_seconds": round(duration_seconds, 3),
        "message": message,
    }


def dependency_status() -> dict[str, dict[str, Any]]:
    """Inspect optional runtime dependencies for friendly preflight messages."""
    has_torch_geometric = importlib.util.find_spec("torch_geometric") is not None
    gnina_binary = find_tool("gnina")
    vina_binary = find_tool("vina")
    return {
        "torch_geometric": {
            "installed": has_torch_geometric,
            "hint": "Install with `pip install torch-geometric` and the matching PyTorch wheel set.",
        },
        "gnina": {
            "installed": gnina_binary is not None,
            "path": gnina_binary,
            "fallback_vina": vina_binary,
            "hint": "Install GNINA and ensure `gnina` is available on PATH, or configure docking to use Vina.",
        },
    }


def ensure_train_dependencies() -> None:
    """Fail early when GNN dependencies are unavailable."""
    status = dependency_status()["torch_geometric"]
    if not status["installed"]:
        raise RuntimeError("Missing dependency: torch-geometric. " + status["hint"])


def ensure_dock_dependencies(engine: str) -> str:
    """Validate docking engine availability and choose an engine."""
    status = dependency_status()["gnina"]
    if engine == "gnina":
        if not status["installed"]:
            raise RuntimeError("Missing dependency: gnina. " + status["hint"])
        return "gnina"

    if engine == "vina":
        if not status["fallback_vina"]:
            raise RuntimeError("Missing dependency: vina. Install AutoDock Vina and add it to PATH.")
        if not status["installed"]:
            LOGGER.warning("GNINA is not installed. Continuing with Vina.")
        return "vina"

    if status["installed"]:
        return "gnina"
    if status["fallback_vina"]:
        LOGGER.warning("GNINA is not installed. Falling back to Vina. %s", status["hint"])
        return "vina"
    raise RuntimeError("No docking engine available. " + status["hint"])


def choose_smiles_column(frame: pd.DataFrame) -> str:
    """Select a supported SMILES column from a dataframe."""
    for column in SMILES_COLUMNS:
        if column in frame.columns:
            return column
    raise ValueError(
        f"Input dataset must contain one of the SMILES columns: {', '.join(SMILES_COLUMNS)}"
    )


def sanitize_filename(value: str) -> str:
    """Convert an identifier into a filesystem-safe file stem."""
    safe = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in value.strip())
    return safe[:80] or "molecule"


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
    from rdkit import Chem

    from data_prep import compute_descriptors, iter_input_records, standardize_molecule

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


def run_filter_step(preprocessed_csv: Path, output_dir: Path) -> Path:
    """Filter the preprocessed dataset and write cleaned_dataset.csv."""
    from data_prep import molecule_passes_filters

    if not preprocessed_csv.exists():
        raise FileNotFoundError(f"Preprocessed dataset does not exist: {preprocessed_csv}")

    frame = pd.read_csv(preprocessed_csv)
    required = {"MW", "LogP", "boron_atom_count"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Preprocessed dataset is missing required columns: {', '.join(sorted(missing))}")

    filtered = frame[frame.apply(lambda row: molecule_passes_filters(row.to_dict()), axis=1)].copy()
    if filtered.empty:
        raise ValueError("No molecules passed the filter step.")

    output_path = output_dir / "cleaned_dataset.csv"
    filtered.to_csv(output_path, index=False)
    LOGGER.info("Filter completed: %s rows written to %s", len(filtered), output_path)
    return output_path


def resolve_training_target(config: dict[str, Any]) -> str:
    """Resolve the regression target column from config with a safe default."""
    return str(config.get("training", {}).get("target_column", "activity_value"))


def validate_training_dataset(cleaned_csv: Path, target_column: str) -> None:
    """Fail early with a clear message when the training target is unavailable."""
    frame = pd.read_csv(cleaned_csv, nrows=5)
    if target_column not in frame.columns:
        available = ", ".join(frame.columns) if len(frame.columns) else "<none>"
        raise ValueError(
            f"Training target column '{target_column}' is missing from {cleaned_csv}. "
            "Ensure the raw CSV/SDF input provides this field so preprocess can preserve it. "
            f"Available columns: {available}"
        )


def run_train_step(cleaned_csv: Path, output_dir: Path, config: dict[str, Any]) -> Path:
    """Train the GNN and save the checkpoint."""
    if not cleaned_csv.exists():
        raise FileNotFoundError(f"Filtered dataset does not exist: {cleaned_csv}")

    ensure_train_dependencies()
    from gn_model import load_dataset, train_model

    target_column = resolve_training_target(config)
    validate_training_dataset(cleaned_csv, target_column)
    dataset = load_dataset(cleaned_csv, target_column)
    output_path = output_dir / "gnn_regressor.pt"
    train_model(
        dataset=dataset,
        output_path=output_path,
        epochs=int(config.get("training", {}).get("epochs", 50)),
        batch_size=int(config.get("training", {}).get("batch_size", 32)),
        learning_rate=float(config.get("training", {}).get("learning_rate", 1e-3)),
        seed=int(config.get("training", {}).get("seed", 42)),
    )
    LOGGER.info("Train step completed: checkpoint written to %s", output_path)
    return output_path


def resolve_docking_inputs(
    config: dict[str, Any], cli_inputs: list[Path]
) -> tuple[Path, Path | None, tuple[float, float, float], tuple[float, float, float], str, int]:
    """Resolve docking parameters from config and CLI."""
    docking_cfg = config.get("docking", {})
    receptor = docking_cfg.get("receptor")
    ligand_dir = docking_cfg.get("ligand_dir")

    if receptor is None:
        raise ValueError("Dock step requires `docking.receptor` in config.yaml.")

    if ligand_dir is None and len(cli_inputs) == 1 and cli_inputs[0].is_dir():
        ligand_dir = str(cli_inputs[0])

    center = tuple(float(value) for value in docking_cfg.get("center", [0.0, 0.0, 0.0]))
    size = tuple(float(value) for value in docking_cfg.get("size", [20.0, 20.0, 20.0]))
    if len(center) != 3 or len(size) != 3:
        raise ValueError("Docking center and size must each contain exactly 3 numeric values.")

    requested_engine = str(docking_cfg.get("engine", "auto"))
    engine = ensure_dock_dependencies(requested_engine)
    top_k = int(docking_cfg.get("top_k", 100))
    return (
        Path(receptor).expanduser().resolve(),
        Path(ligand_dir).expanduser().resolve() if ligand_dir is not None else None,
        center,
        size,
        engine,
        top_k,
    )


def generate_ligand_directory(cleaned_csv: Path, output_dir: Path) -> Path:
    """Materialize filtered SMILES into per-compound SDF files for docking."""
    from rdkit import Chem

    if not cleaned_csv.exists():
        raise FileNotFoundError(f"Filtered dataset does not exist: {cleaned_csv}")

    frame = pd.read_csv(cleaned_csv)
    smiles_column = choose_smiles_column(frame)
    staging_dir = output_dir / "generated_ligands"

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    written = 0
    for index, row in frame.iterrows():
        smiles = str(row[smiles_column]).strip()
        if not smiles:
            LOGGER.warning("Skipping docking ligand generation for row %s: empty SMILES", index)
            continue

        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            LOGGER.warning("Skipping docking ligand generation for row %s: invalid SMILES %s", index, smiles)
            continue

        compound_id = str(row["compound_id"]) if "compound_id" in frame.columns else f"molecule_{index}"
        mol.SetProp("_Name", compound_id)
        output_path = staging_dir / f"{index:04d}_{sanitize_filename(compound_id)}.sdf"
        writer = Chem.SDWriter(str(output_path))
        writer.write(mol)
        writer.close()
        written += 1

    if written == 0:
        raise ValueError(f"No valid ligands could be generated from {cleaned_csv}")

    LOGGER.info("Generated %s docking ligand files in %s", written, staging_dir)
    return staging_dir


def run_dock_step(
    output_dir: Path, config: dict[str, Any], cli_inputs: list[Path], state: dict[str, Any]
) -> Path:
    """Run batch docking and write docking_results.csv."""
    receptor, ligand_dir, center, size, engine, top_k = resolve_docking_inputs(config, cli_inputs)
    if not receptor.exists():
        raise FileNotFoundError(f"Docking receptor does not exist: {receptor}")

    if ligand_dir is None:
        cleaned_csv = Path(state.setdefault("artifacts", {}).get("cleaned_csv", output_dir / "cleaned_dataset.csv"))
        ligand_dir = generate_ligand_directory(cleaned_csv, output_dir)
    elif not ligand_dir.exists():
        raise FileNotFoundError(f"Docking ligand directory does not exist: {ligand_dir}")

    output_path = output_dir / "docking_results.csv"
    results = batch_dock(
        receptor_path=receptor,
        ligand_dir=ligand_dir,
        engine=engine,
        center=center,
        size=size,
        top_k=top_k,
    )
    results.to_csv(output_path, index=False)
    LOGGER.info("Dock step completed: %s rows written to %s", len(results), output_path)
    return output_path


def run_analyze_step(cleaned_csv: Path, output_dir: Path) -> Path:
    """Run boron-specific analysis and write the JSON report."""
    if not cleaned_csv.exists():
        raise FileNotFoundError(f"Filtered dataset does not exist: {cleaned_csv}")

    frame = pd.read_csv(cleaned_csv)
    report = analyze_frame(frame)
    output_path = output_dir / "boron_safety_report.json"
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    LOGGER.info("Analyze step completed: report written to %s", output_path)
    return output_path


def should_skip_step(step: str, selected_step: str, resume: bool, state: dict[str, Any]) -> bool:
    """Decide whether a step should be skipped."""
    if selected_step != "all" and step != selected_step:
        return True
    if not resume:
        return False
    return state.get("steps", {}).get(step, {}).get("status") == "completed"


def resolve_inputs(cli_inputs: list[str]) -> list[Path]:
    """Resolve and validate CLI input paths."""
    resolved = [Path(item).expanduser().resolve() for item in cli_inputs]
    for path in resolved:
        if not path.exists():
            raise FileNotFoundError(f"Input path does not exist: {path}")
    return resolved


def run_step(
    step: str,
    state: dict[str, Any],
    output_dir: Path,
    config: dict[str, Any],
    cli_inputs: list[Path],
) -> Path | None:
    """Execute a single pipeline step."""
    artifacts = state.setdefault("artifacts", {})

    if step == "preprocess":
        if not cli_inputs:
            raise ValueError("Preprocess step requires at least one input file via --input.")
        artifact = run_preprocess_step(cli_inputs, output_dir)
        artifacts["preprocessed_csv"] = str(artifact)
        return artifact

    if step == "filter":
        preprocessed_csv = Path(artifacts.get("preprocessed_csv", output_dir / "preprocessed_dataset.csv"))
        artifact = run_filter_step(preprocessed_csv, output_dir)
        artifacts["cleaned_csv"] = str(artifact)
        return artifact

    if step == "train":
        cleaned_csv = Path(artifacts.get("cleaned_csv", output_dir / "cleaned_dataset.csv"))
        artifact = run_train_step(cleaned_csv, output_dir, config)
        artifacts["model_checkpoint"] = str(artifact)
        return artifact

    if step == "dock":
        artifact = run_dock_step(output_dir, config, cli_inputs, state)
        artifacts["docking_results"] = str(artifact)
        return artifact

    if step == "analyze":
        cleaned_csv = Path(artifacts.get("cleaned_csv", output_dir / "cleaned_dataset.csv"))
        artifact = run_analyze_step(cleaned_csv, output_dir)
        artifacts["analysis_report"] = str(artifact)
        return artifact

    raise ValueError(f"Unsupported step: {step}")


def main() -> int:
    """Run the requested pipeline workflow."""
    parser = build_parser()
    args = parser.parse_args()
    log_path = configure_logging(args.verbose)

    try:
        config_path = Path(args.config).expanduser().resolve()
        output_dir = Path(args.output).expanduser().resolve()
        cli_inputs = resolve_inputs(args.input)
        config = load_config(config_path)
        state_path = DEFAULT_STATE_FILE.resolve()
        state = load_state(state_path)
        LOGGER.info("Pipeline log file: %s", log_path)
        LOGGER.info("State file: %s", state_path)

        for step in PIPELINE_STEPS:
            if should_skip_step(step, args.step, args.resume, state):
                LOGGER.info("Skipping step '%s'", step)
                continue

            started = datetime.utcnow().isoformat() + "Z"
            start_time = time.perf_counter()
            LOGGER.info("Starting step '%s'", step)

            try:
                artifact = run_step(step, state, output_dir, config, cli_inputs)
                duration = time.perf_counter() - start_time
                ended = datetime.utcnow().isoformat() + "Z"
                message = f"Completed successfully. Artifact: {artifact}" if artifact else "Completed successfully."
                mark_step_state(state, step, "completed", started, ended, duration, message)
                save_state(state_path, state)
                LOGGER.info("Completed step '%s' in %.2fs", step, duration)
            except Exception as exc:
                duration = time.perf_counter() - start_time
                ended = datetime.utcnow().isoformat() + "Z"
                mark_step_state(state, step, "failed", started, ended, duration, str(exc))
                save_state(state_path, state)
                LOGGER.exception("Step '%s' failed after %.2fs: %s", step, duration, exc)
                return 1

            if args.step != "all":
                break

        return 0
    except Exception as exc:
        LOGGER.exception("Pipeline execution failed before step dispatch: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
