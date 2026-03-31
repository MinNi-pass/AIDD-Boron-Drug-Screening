"""Boron-focused safety and BNCT suitability heuristics.

This script consumes a descriptor-bearing CSV file and produces a JSON safety
report tailored to boron-containing compounds. The output includes heuristic
assessments for pH-dependent boronic acid hydrolysis stability, boric acid
equivalent burden, and blood-brain barrier penetration.

The models implemented here are heuristics intended for triage, not a
replacement for wet-lab validation.

Example:
    python src/boron_analyzer.py --input cleaned_dataset.csv --output boron_safety_report.json
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

LOGGER = logging.getLogger("boron_analyzer")
BORIC_ACID_MW = 61.83


def configure_logging(verbose: bool) -> None:
    """Configure root logging."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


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


def estimate_hydrolysis_profile(logp: float, tpsa: float, boron_count: int) -> dict[str, object]:
    """Estimate pH-dependent hydrolysis stability for boronic acids."""
    profile: dict[str, object] = {}
    for ph in (5.5, 7.4, 8.5):
        score = 0.72
        score -= abs(ph - 7.4) * 0.12
        score -= boron_count * 0.04
        score -= max(tpsa - 75.0, 0.0) * 0.0015
        score += min(logp, 3.5) * 0.03
        clamped = round(clamp(score, 0.05, 0.95), 3)
        profile[str(ph)] = {
            "stability_score": clamped,
            "stability_label": classify_score(clamped, 0.7, 0.45),
        }
    return profile


def boric_acid_equivalent_percent(mw: float, boron_count: int) -> float:
    """Approximate the boric acid equivalent burden as a mass percent."""
    if mw <= 0:
        raise ValueError("Molecular weight must be positive.")
    equivalent = (boron_count * BORIC_ACID_MW / mw) * 100.0
    return round(equivalent, 3)


def toxicity_risk(equivalent_percent: float) -> str:
    """Coarse early-screen toxicity bucket from boric acid equivalent load."""
    if equivalent_percent >= 30.0:
        return "high"
    if equivalent_percent >= 15.0:
        return "medium"
    return "low"


def estimate_bbb_penetration(mw: float, logp: float, tpsa: float) -> dict[str, object]:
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

    return {"bbb_score": score, "bbb_label": label}


def analyze_frame(frame: pd.DataFrame) -> dict[str, object]:
    """Generate a boron safety report from a descriptor dataframe."""
    required_columns = {"compound_id", "MW", "LogP", "TPSA", "boron_atom_count"}
    missing = required_columns.difference(frame.columns)
    if missing:
        raise ValueError(f"Input CSV is missing required columns: {', '.join(sorted(missing))}")

    records: list[dict[str, object]] = []
    likely_bbb = 0
    high_toxicity = 0

    for _, row in frame.iterrows():
        boron_count = int(row["boron_atom_count"])
        hydrolysis = estimate_hydrolysis_profile(
            logp=float(row["LogP"]),
            tpsa=float(row["TPSA"]),
            boron_count=boron_count,
        )
        equivalent_percent = boric_acid_equivalent_percent(float(row["MW"]), boron_count)
        bbb = estimate_bbb_penetration(
            mw=float(row["MW"]),
            logp=float(row["LogP"]),
            tpsa=float(row["TPSA"]),
        )
        toxicity = toxicity_risk(equivalent_percent)

        if bbb["bbb_label"] == "likely":
            likely_bbb += 1
        if toxicity == "high":
            high_toxicity += 1

        records.append(
            {
                "compound_id": str(row["compound_id"]),
                "boron_atom_count": boron_count,
                "hydrolysis_profile": hydrolysis,
                "boric_acid_equivalent_percent": equivalent_percent,
                "toxicity_risk": toxicity,
                "bbb_penetration": bbb,
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "assumptions": {
            "report_type": "heuristic triage",
            "bnct_focus": "Compounds with likely BBB penetration may be prioritized for CNS-oriented BNCT studies.",
            "hydrolysis_model": "pH-dependent heuristic calibrated around neutral physiological pH.",
        },
        "summary": {
            "compound_count": len(records),
            "likely_bbb_count": likely_bbb,
            "high_toxicity_count": high_toxicity,
        },
        "molecules": records,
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
    configure_logging(args.verbose)

    try:
        input_path = Path(args.input).expanduser().resolve()
        output_path = Path(args.output).expanduser().resolve()
        if not input_path.exists():
            raise FileNotFoundError(f"Input CSV does not exist: {input_path}")

        frame = pd.read_csv(input_path)
        report = analyze_frame(frame)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        LOGGER.info("Saved boron safety report to %s", output_path)
        return 0
    except Exception as exc:
        LOGGER.exception("Boron analysis failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
