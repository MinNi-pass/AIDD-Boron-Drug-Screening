"""Heuristic BNCT-oriented boron analysis for filtered compound tables.

This module produces a JSON report for descriptor-bearing boron-containing
compound tables. It is intended for early-stage triage only.

Important:
1. All outputs are heuristic proxies.
2. The boron load flag is not a formal toxicity prediction.
3. BBB estimation is mainly suitable for small-molecule use cases.
4. Experimental validation remains necessary.
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.utils.logging import configure_cli_logging

LOGGER = logging.getLogger("curation.boron_analysis")
BORIC_ACID_MW = 61.83

REQUIRED_COLUMNS = {
    "compound_id",
    "MW",
    "LogP",
    "TPSA",
    "boron_atom_count",
}

# TODO: Revisit whether these heuristic scores belong under curation or a
# dedicated reporting module once the scientific reporting layer is formalized.


def clamp(value: float, low: float, high: float) -> float:
    """Clamp a numeric value into a closed interval."""
    return max(low, min(high, value))


def classify_score(score: float, high_cutoff: float, medium_cutoff: float) -> str:
    """Map a continuous score to a categorical label."""
    if score >= high_cutoff:
        return "high"
    if score >= medium_cutoff:
        return "medium"
    return "low"


def safe_str(value: Any) -> str:
    """Convert a value to a safe string."""
    if pd.isna(value):
        return ""
    return str(value)


def infer_boron_chemotype(row: pd.Series) -> str:
    """Infer a coarse boron chemotype.

    Current behavior is intentionally conservative.
    If no trustworthy annotation is available, return 'unknown'.
    """
    chemotype = row.get("boron_chemotype", None)
    if chemotype is not None and not pd.isna(chemotype):
        return str(chemotype).strip().lower()
    return "unknown"


def validate_input_frame(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Validate and normalize the input descriptor table.

    Returns
    -------
    valid_frame
        DataFrame containing rows that pass basic sanity checks.
    invalid_records
        Row-level exclusion records with reasons.
    """
    missing = REQUIRED_COLUMNS.difference(frame.columns)
    if missing:
        raise ValueError(
            f"Input CSV is missing required columns: {', '.join(sorted(missing))}"
        )

    working = frame.copy()
    invalid_records: list[dict[str, Any]] = []

    numeric_columns = ["MW", "LogP", "TPSA", "boron_atom_count"]
    for col in numeric_columns:
        working[col] = pd.to_numeric(working[col], errors="coerce")

    valid_mask = pd.Series(True, index=working.index)

    for idx, row in working.iterrows():
        compound_id = safe_str(row.get("compound_id", f"row_{idx}"))

        missing_fields = [
            col for col in ["compound_id", "MW", "LogP", "TPSA", "boron_atom_count"]
            if pd.isna(row[col])
        ]
        if missing_fields:
            invalid_records.append(
                {
                    "row_index": int(idx),
                    "compound_id": compound_id,
                    "error_type": "missing_required_value",
                    "error_message": f"Missing required fields: {', '.join(missing_fields)}",
                }
            )
            valid_mask.loc[idx] = False
            continue

        mw = float(row["MW"])
        tpsa = float(row["TPSA"])
        boron_count = float(row["boron_atom_count"])

        if mw <= 0:
            invalid_records.append(
                {
                    "row_index": int(idx),
                    "compound_id": compound_id,
                    "error_type": "invalid_mw",
                    "error_message": "MW must be positive.",
                }
            )
            valid_mask.loc[idx] = False
            continue

        if tpsa < 0:
            invalid_records.append(
                {
                    "row_index": int(idx),
                    "compound_id": compound_id,
                    "error_type": "invalid_tpsa",
                    "error_message": "TPSA must be non-negative.",
                }
            )
            valid_mask.loc[idx] = False
            continue

        if boron_count < 0:
            invalid_records.append(
                {
                    "row_index": int(idx),
                    "compound_id": compound_id,
                    "error_type": "invalid_boron_count",
                    "error_message": "boron_atom_count must be non-negative.",
                }
            )
            valid_mask.loc[idx] = False
            continue

        if not float(boron_count).is_integer():
            invalid_records.append(
                {
                    "row_index": int(idx),
                    "compound_id": compound_id,
                    "error_type": "non_integer_boron_count",
                    "error_message": "boron_atom_count must represent an integer.",
                }
            )
            valid_mask.loc[idx] = False
            continue

    valid_frame = working.loc[valid_mask].copy()
    valid_frame["boron_atom_count"] = valid_frame["boron_atom_count"].astype(int)

    duplicate_ids = valid_frame["compound_id"].duplicated(keep=False)
    if duplicate_ids.any():
        LOGGER.warning(
            "Detected %d rows with duplicated compound_id values.",
            int(duplicate_ids.sum()),
        )

    return valid_frame, invalid_records


def estimate_hydrolysis_profile(
    logp: float,
    tpsa: float,
    boron_count: int,
    boron_chemotype: str,
) -> dict[str, Any]:
    """Estimate a coarse pH-dependent hydrolysis stability profile.

    This heuristic is mainly intended for small-molecule boronic-acid-like
    settings. Confidence is lower for clusters, carriers, and unclear chemotypes.
    """
    applicable_chemotypes = {"boronic_acid", "boronic_ester", "unknown"}

    if boron_chemotype not in applicable_chemotypes:
        return {
            "status": "low_confidence",
            "applicability_domain": "small_molecule_boronic_acid_like",
            "scope_note": (
                f"Hydrolysis heuristic was not designed for chemotype '{boron_chemotype}'."
            ),
        }

    profile: dict[str, Any] = {
        "status": "ok",
        "applicability_domain": "small_molecule_boronic_acid_like",
        "scope_note": (
            "Descriptor-based hydrolysis proxy centered near physiological pH. "
            "Use only for early triage."
        ),
        "by_ph": {},
    }

    for ph in (5.5, 7.4, 8.5):
        score = 0.72
        score -= abs(ph - 7.4) * 0.12
        score -= boron_count * 0.04
        score -= max(tpsa - 75.0, 0.0) * 0.0015
        score += min(logp, 3.5) * 0.03
        clamped = round(clamp(score, 0.05, 0.95), 3)

        profile["by_ph"][str(ph)] = {
            "stability_score": clamped,
            "stability_label": classify_score(clamped, 0.7, 0.45),
        }

    return profile


def boric_acid_equivalent_percent(mw: float, boron_count: int) -> float:
    """Approximate a theoretical boric-acid-equivalent burden as a mass percent."""
    if mw <= 0:
        raise ValueError("Molecular weight must be positive.")
    equivalent = (boron_count * BORIC_ACID_MW / mw) * 100.0
    return round(equivalent, 3)


def boron_load_risk_flag(equivalent_percent: float) -> str:
    """Coarse burden flag from theoretical boric-acid-equivalent percent.

    This is a compositional proxy only.
    It should not be interpreted as a direct toxicity estimate.
    """
    if equivalent_percent >= 30.0:
        return "high"
    if equivalent_percent >= 15.0:
        return "medium"
    return "low"


def toxicity_risk(equivalent_percent: float) -> str:
    """Backward-compatible alias for historical pipeline usage."""
    return boron_load_risk_flag(equivalent_percent)


def estimate_bbb_penetration(mw: float, logp: float, tpsa: float) -> dict[str, Any]:
    """Estimate BBB penetration using a compact medicinal-chemistry heuristic."""
    score = 0.60
    score += 0.12 if 1.5 <= logp <= 3.5 else -0.08
    score += 0.12 if tpsa <= 90.0 else -0.15
    score += 0.10 if mw <= 450.0 else -0.12
    score = round(clamp(score, 0.05, 0.95), 3)

    if score >= 0.65:
        label = "likely"
    elif score >= 0.45:
        label = "uncertain"
    else:
        label = "unlikely"

    return {
        "bbb_score": score,
        "bbb_label": label,
        "applicability_domain": "small_molecule_only",
        "scope_note": (
            "Descriptor-based BBB proxy for small molecules. "
            "Interpret cautiously for carrier-mediated or non-classical BNCT systems."
        ),
    }


def analyze_row(row: pd.Series, row_index: int) -> dict[str, Any]:
    """Analyze one compound row and return a structured report record."""
    compound_id = safe_str(row["compound_id"])
    boron_count = int(row["boron_atom_count"])
    mw = float(row["MW"])
    logp = float(row["LogP"])
    tpsa = float(row["TPSA"])
    boron_chemotype = infer_boron_chemotype(row)

    hydrolysis = estimate_hydrolysis_profile(
        logp=logp,
        tpsa=tpsa,
        boron_count=boron_count,
        boron_chemotype=boron_chemotype,
    )
    equivalent_percent = boric_acid_equivalent_percent(mw, boron_count)
    load_flag = boron_load_risk_flag(equivalent_percent)
    bbb = estimate_bbb_penetration(mw=mw, logp=logp, tpsa=tpsa)

    record: dict[str, Any] = {
        "row_index": row_index,
        "compound_id": compound_id,
        "boron_atom_count": boron_count,
        "boron_chemotype": boron_chemotype,
        "hydrolysis_profile": hydrolysis,
        "boric_acid_equivalent_percent": equivalent_percent,
        "toxicity_risk": load_flag,
        "boron_load_risk_flag": load_flag,
        "bbb_penetration": bbb,
    }

    optional_fields = ["source", "source_id", "smiles_std", "name"]
    for field in optional_fields:
        if field in row.index and not pd.isna(row[field]):
            record[field] = safe_str(row[field])

    return record


def analyze_frame(frame: pd.DataFrame) -> dict[str, Any]:
    """Generate a boron heuristic report from a descriptor dataframe."""
    input_count = len(frame)
    valid_frame, invalid_records = validate_input_frame(frame)

    records: list[dict[str, Any]] = []
    failed_records: list[dict[str, Any]] = list(invalid_records)

    likely_bbb = 0
    high_boron_load = 0

    for idx, row in valid_frame.iterrows():
        compound_id = safe_str(row.get("compound_id", f"row_{idx}"))
        try:
            record = analyze_row(row, row_index=int(idx))
            if record["bbb_penetration"]["bbb_label"] == "likely":
                likely_bbb += 1
            if record["boron_load_risk_flag"] == "high":
                high_boron_load += 1
            records.append(record)
        except Exception as exc:
            LOGGER.warning(
                "Failed to analyze compound_id=%s at row=%s: %s",
                compound_id,
                idx,
                exc,
            )
            failed_records.append(
                {
                    "row_index": int(idx),
                    "compound_id": compound_id,
                    "error_type": type(exc).__name__,
                    "error_message": str(exc),
                }
            )

    processed_count = len(records)
    failed_count = len(failed_records)
    processable_count = len(valid_frame)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_type": "heuristic triage",
        "model_version": "0.2.0",
        "assumptions": {
            "general_note": (
                "This report is intended for early screening and prioritization only. "
                "It does not replace experimental pharmacology, toxicology, or BNCT validation."
            ),
            "bnct_focus": (
                "BBB-related output is mainly relevant for CNS-oriented small-molecule BNCT scenarios. "
                "Many BNCT studies also require tumor selectivity, delivery efficiency, and "
                "normal-tissue exposure assessment."
            ),
            "hydrolysis_model": (
                "A pH-dependent descriptor heuristic centered near physiological pH. "
                "Confidence is limited outside small-molecule boronic-acid-like settings."
            ),
            "boron_load_flag": (
                "The boron load flag is a theoretical compositional proxy derived from "
                "boric-acid-equivalent mass and is not a direct toxicity estimate."
            ),
            "bbb_model": "BBB output is a compact medicinal-chemistry heuristic for small molecules.",
        },
        "summary": {
            "input_count": input_count,
            "processable_count": processable_count,
            "processed_count": processed_count,
            "failed_count": failed_count,
            "likely_bbb_count": likely_bbb,
            "high_boron_load_flag_count": high_boron_load,
        },
        "molecules": records,
        "failed_records": failed_records,
    }


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line interface parser."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Descriptor CSV input.")
    parser.add_argument(
        "--output",
        default="boron_safety_report.json",
        help="Output JSON path. Defaults to boron_safety_report.json",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def main() -> int:
    """Run the boron safety analysis workflow."""
    parser = build_parser()
    args = parser.parse_args()
    configure_cli_logging(args.verbose)

    try:
        input_path = Path(args.input).expanduser().resolve()
        output_path = Path(args.output).expanduser().resolve()

        if not input_path.exists():
            raise FileNotFoundError(f"Input CSV does not exist: {input_path}")

        frame = pd.read_csv(input_path)
        report = analyze_frame(frame)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        LOGGER.info("Saved boron safety report to %s", output_path)
        LOGGER.info(
            "Summary: input=%d, processable=%d, processed=%d, failed=%d",
            report["summary"]["input_count"],
            report["summary"]["processable_count"],
            report["summary"]["processed_count"],
            report["summary"]["failed_count"],
        )
        return 0

    except Exception as exc:
        LOGGER.exception("Boron analysis failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())