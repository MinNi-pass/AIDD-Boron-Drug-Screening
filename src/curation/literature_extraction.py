"""Utilities for extracting BNCT literature evidence from Zotero JSON exports.

This module turns Zotero note exports with embedded machine-readable JSON blocks
into layered CSV outputs suitable for the AIDD boron workflow.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import logging
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from src.utils.logging import configure_cli_logging

try:
    from rdkit import Chem
    from rdkit.Chem import Descriptors, rdMolDescriptors
except ImportError:  # pragma: no cover - optional in lightweight environments
    Chem = None
    Descriptors = None
    rdMolDescriptors = None

LOGGER = logging.getLogger("curation.literature_extraction")

STRUCTURED_BLOCK_START = "AIDD_STRUCTURED_JSON_START"
STRUCTURED_BLOCK_END = "AIDD_STRUCTURED_JSON_END"
DEFAULT_SCHEMA_VERSION = "1.0"

TRAINING_COLUMNS = [
    "compound_id",
    "source",
    "source_id",
    "name",
    "smiles_raw",
    "smiles_std",
    "inchi",
    "inchikey",
    "formula",
    "molecular_weight",
    "boron_count",
    "boron_fraction_wt",
    "charge",
    "target_name",
    "target_id",
    "activity_type",
    "activity_value",
    "activity_unit",
    "assay_type",
    "species",
    "confidence_note",
    "curation_status",
    "retrieval_date",
    "doi",
    "journal",
    "year",
    "delivery_modality",
    "tumor_model",
    "cell_line",
    "tn_ratio",
    "boron_uptake_value",
    "boron_uptake_unit",
    "efficacy_summary",
    "toxicity_summary",
    "dataset_candidate",
    "docking_candidate",
    "priority",
    "manual_or_ai",
    "zotero_item_key",
    "zotero_note_key",
]

PAPER_COLUMNS = [
    "zotero_item_key",
    "zotero_note_key",
    "schema_version",
    "extraction_status",
    "title",
    "year",
    "journal",
    "doi",
    "url",
    "authors",
    "tags",
    "retrieval_date",
]

COMPOUND_COLUMNS = [
    "compound_id",
    "zotero_item_key",
    "zotero_note_key",
    "schema_version",
    "extraction_status",
    "title",
    "doi",
    "journal",
    "year",
    "retrieval_date",
    "compound_name",
    "compound_aliases",
    "compound_role",
    "smiles_raw",
    "inchi",
    "inchikey",
    "formula",
    "molecular_weight_reported",
    "charge_reported",
    "boron_chemotype",
    "boron_count_reported",
    "boron_fraction_wt_reported",
    "delivery_modality",
    "target_name",
    "species",
    "cell_line",
    "tumor_model",
    "subcellular_targeting",
    "tn_ratio",
    "boron_uptake_value",
    "boron_uptake_unit",
    "efficacy_summary",
    "toxicity_summary",
    "dataset_candidate",
    "docking_candidate",
    "priority",
    "evidence_note",
    "synthesis_record_count",
]

SYNTHESIS_COLUMNS = [
    "compound_id",
    "zotero_item_key",
    "zotero_note_key",
    "schema_version",
    "step_index",
    "product_name",
    "product_smiles",
    "starting_materials",
    "reagents",
    "catalysts",
    "solvents",
    "temperature",
    "time",
    "yield_percent",
    "purification",
    "evidence_note",
]

AUDIT_COLUMNS = [
    "stage",
    "item_key",
    "note_key",
    "compound_id",
    "failure_reason",
    "raw_snippet",
]

PERIODIC_TABLE = Chem.GetPeriodicTable() if Chem is not None else None


@dataclass(frozen=True)
class ParsedNote:
    """Structured note payload paired with Zotero context."""

    item: dict[str, Any]
    note: dict[str, Any]
    payload: dict[str, Any]


def _now_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _safe_string(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _safe_number(value: Any) -> float | int | None:
    if value in (None, "", "unknown", "null"):
        return None
    if isinstance(value, (int, float)):
        return value
    text = _safe_string(value)
    if not text:
        return None
    try:
        numeric = float(text)
    except ValueError:
        return None
    if numeric.is_integer():
        return int(numeric)
    return numeric


def _to_csv_scalar(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _slugify(text: str) -> str:
    collapsed = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return collapsed or "compound"


def _extract_year(text: Any) -> str:
    value = _safe_string(text)
    match = re.search(r"(19|20)\d{2}", value)
    return match.group(0) if match else ""


def _extract_authors(item: dict[str, Any]) -> list[str]:
    creators = item.get("creators", [])
    authors: list[str] = []
    if not isinstance(creators, list):
        return authors
    for creator in creators:
        if not isinstance(creator, dict):
            continue
        if creator.get("creatorType") not in {None, "", "author"}:
            continue
        full_name = " ".join(
            part for part in [_safe_string(creator.get("firstName")), _safe_string(creator.get("lastName"))] if part
        ).strip()
        if not full_name:
            full_name = _safe_string(creator.get("name"))
        if full_name:
            authors.append(full_name)
    return authors


def _extract_tags(item: dict[str, Any]) -> list[str]:
    raw_tags = item.get("tags", [])
    tags: list[str] = []
    if not isinstance(raw_tags, list):
        return tags
    for tag in raw_tags:
        if isinstance(tag, dict):
            value = _safe_string(tag.get("tag"))
        else:
            value = _safe_string(tag)
        if value:
            tags.append(value)
    return tags


def _strip_html_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


def extract_structured_json_block(note_html: str) -> dict[str, Any]:
    """Extract the machine-readable JSON payload from an HTML Zotero note."""
    match = re.search(
        rf"{STRUCTURED_BLOCK_START}(.*?){STRUCTURED_BLOCK_END}",
        note_html,
        flags=re.DOTALL,
    )
    if not match:
        raise ValueError(
            f"Missing structured JSON markers: {STRUCTURED_BLOCK_START} / {STRUCTURED_BLOCK_END}"
        )

    block = html.unescape(match.group(1))
    block = _strip_html_tags(block).strip()
    if not block:
        raise ValueError("Structured JSON block is empty.")

    try:
        payload = json.loads(block)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid structured JSON block: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("Structured JSON block must decode to an object.")
    return payload


def _iter_top_level_items(export_data: Any) -> list[dict[str, Any]]:
    if isinstance(export_data, list):
        return [entry for entry in export_data if isinstance(entry, dict)]
    if isinstance(export_data, dict):
        if isinstance(export_data.get("items"), list):
            return [entry for entry in export_data["items"] if isinstance(entry, dict)]
        return [export_data]
    raise ValueError("Zotero export must be a JSON object or array.")


def _iter_nested_note_candidates(item: dict[str, Any]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for key in ("notes", "children", "items"):
        children = item.get(key, [])
        if not isinstance(children, list):
            continue
        for child in children:
            if not isinstance(child, dict):
                continue
            if child.get("itemType") == "note" or "note" in child:
                candidates.append(child)
    return candidates


def _build_paper_metadata(item: dict[str, Any], payload: dict[str, Any], note: dict[str, Any]) -> dict[str, Any]:
    payload_paper = payload.get("paper", {})
    if not isinstance(payload_paper, dict):
        payload_paper = {}

    item_key = _safe_string(item.get("key"))
    note_key = _safe_string(note.get("key"))
    authors = payload_paper.get("authors")
    if not isinstance(authors, list):
        authors = _extract_authors(item)
    tags = payload_paper.get("tags")
    if not isinstance(tags, list):
        tags = _extract_tags(item)

    retrieval_date = _safe_string(payload_paper.get("retrieval_date")) or _now_iso()

    return {
        "zotero_item_key": _safe_string(payload_paper.get("zotero_item_key")) or item_key,
        "zotero_note_key": note_key,
        "title": _safe_string(payload_paper.get("title")) or _safe_string(item.get("title")),
        "year": _safe_string(payload_paper.get("year")) or _extract_year(item.get("date")),
        "journal": _safe_string(payload_paper.get("journal")) or _safe_string(item.get("publicationTitle")),
        "doi": _safe_string(payload_paper.get("doi")) or _safe_string(item.get("DOI")),
        "url": _safe_string(payload_paper.get("url")) or _safe_string(item.get("url")),
        "authors": authors,
        "tags": tags,
        "retrieval_date": retrieval_date,
    }


def iter_parsed_notes(
    export_data: Any,
    schema_version: str,
    audit_rows: list[dict[str, Any]],
) -> list[ParsedNote]:
    """Collect structured notes from a Zotero export payload."""
    items = _iter_top_level_items(export_data)
    standalone_notes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in items:
        if entry.get("itemType") == "note":
            parent_key = _safe_string(entry.get("parentItem"))
            if parent_key:
                standalone_notes[parent_key].append(entry)

    parsed_notes: list[ParsedNote] = []
    for item in items:
        if item.get("itemType") == "note":
            continue

        seen_note_keys: set[str] = set()
        note_candidates = _iter_nested_note_candidates(item) + standalone_notes.get(_safe_string(item.get("key")), [])

        for note in note_candidates:
            note_key = _safe_string(note.get("key"))
            if note_key and note_key in seen_note_keys:
                continue
            seen_note_keys.add(note_key)

            note_html = _safe_string(note.get("note"))
            if not note_html or STRUCTURED_BLOCK_START not in note_html:
                continue

            try:
                payload = extract_structured_json_block(note_html)
                version = _safe_string(payload.get("schema_version"))
                if version != schema_version:
                    raise ValueError(
                        f"Schema version mismatch: expected {schema_version}, got {version or 'missing'}"
                    )
                parsed_notes.append(ParsedNote(item=item, note=note, payload=payload))
            except Exception as exc:
                audit_rows.append(
                    {
                        "stage": "parse_note",
                        "item_key": _safe_string(item.get("key")),
                        "note_key": note_key,
                        "compound_id": "",
                        "failure_reason": str(exc),
                        "raw_snippet": note_html[:500],
                    }
                )

    return parsed_notes


def _compound_id(item_key: str, compound_name: str, ordinal: int) -> str:
    return f"zotero_{item_key}_{_slugify(compound_name)}_{ordinal}"


def _charge_from_mol(mol: Chem.Mol) -> int:
    return sum(atom.GetFormalCharge() for atom in mol.GetAtoms())


def _boron_fraction_wt(mol: Chem.Mol) -> float:
    if Descriptors is None or PERIODIC_TABLE is None:
        raise ImportError("RDKit is required to compute boron_fraction_wt.")
    molecular_weight = Descriptors.MolWt(mol)
    if molecular_weight <= 0:
        return 0.0
    boron_mass = 0.0
    for atom in mol.GetAtoms():
        if atom.GetAtomicNum() == 5:
            boron_mass += PERIODIC_TABLE.GetAtomicWeight(5)
    return round((boron_mass / molecular_weight) * 100.0, 4)


def _standardize_smiles(smiles_raw: str) -> dict[str, Any]:
    if Chem is None or rdMolDescriptors is None:
        raise ImportError("RDKit is required for SMILES standardization.")
    from src.chemistry.standardization import compute_descriptors, standardize_molecule

    mol = Chem.MolFromSmiles(smiles_raw, sanitize=False)
    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles_raw}")
    standardized = standardize_molecule(mol)
    if standardized.GetNumAtoms() == 0:
        raise ValueError("Empty molecule after standardization.")

    descriptors = compute_descriptors(standardized)
    return {
        "smiles_std": Chem.MolToSmiles(standardized, canonical=True),
        "formula": rdMolDescriptors.CalcMolFormula(standardized),
        "molecular_weight": round(float(descriptors["MW"]), 4),
        "boron_count": int(descriptors["boron_atom_count"]),
        "boron_fraction_wt": _boron_fraction_wt(standardized),
        "charge": _charge_from_mol(standardized),
    }


def _manual_or_ai(extraction_status: str) -> str:
    return "manual" if extraction_status == "manual_curated" else "ai"


def _curation_status(extraction_status: str) -> str:
    if extraction_status == "manual_curated":
        return "manual_curated"
    if extraction_status == "ai_extracted":
        return "ai_extracted"
    return "ai_extracted_review_needed"


def build_records(
    parsed_notes: list[ParsedNote],
    run_standardization: bool,
    audit_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Expand parsed notes into paper, compound, synthesis, and training records."""
    paper_rows: list[dict[str, Any]] = []
    compound_rows: list[dict[str, Any]] = []
    synthesis_rows: list[dict[str, Any]] = []
    training_rows: list[dict[str, Any]] = []

    for parsed in parsed_notes:
        payload = parsed.payload
        extraction_status = _safe_string(payload.get("extraction_status")) or "ai_extracted_review_needed"
        paper = _build_paper_metadata(parsed.item, payload, parsed.note)

        paper_rows.append(
            {
                "zotero_item_key": paper["zotero_item_key"],
                "zotero_note_key": paper["zotero_note_key"],
                "schema_version": _safe_string(payload.get("schema_version")),
                "extraction_status": extraction_status,
                "title": paper["title"],
                "year": paper["year"],
                "journal": paper["journal"],
                "doi": paper["doi"],
                "url": paper["url"],
                "authors": _to_csv_scalar(paper["authors"]),
                "tags": _to_csv_scalar(paper["tags"]),
                "retrieval_date": paper["retrieval_date"],
            }
        )

        compounds = payload.get("compounds", [])
        if not isinstance(compounds, list):
            audit_rows.append(
                {
                    "stage": "validate_payload",
                    "item_key": paper["zotero_item_key"],
                    "note_key": paper["zotero_note_key"],
                    "compound_id": "",
                    "failure_reason": "Payload field 'compounds' must be a list.",
                    "raw_snippet": json.dumps(payload, ensure_ascii=False)[:500],
                }
            )
            continue

        for index, compound in enumerate(compounds, start=1):
            if not isinstance(compound, dict):
                audit_rows.append(
                    {
                        "stage": "validate_compound",
                        "item_key": paper["zotero_item_key"],
                        "note_key": paper["zotero_note_key"],
                        "compound_id": "",
                        "failure_reason": "Compound entry must be an object.",
                        "raw_snippet": json.dumps(compound, ensure_ascii=False)[:500],
                    }
                )
                continue

            compound_name = _safe_string(compound.get("compound_name")) or f"compound_{index}"
            compound_id = _compound_id(paper["zotero_item_key"], compound_name, index)
            synthesis_records = compound.get("synthesis_records", [])
            if not isinstance(synthesis_records, list):
                synthesis_records = []

            compound_rows.append(
                {
                    "compound_id": compound_id,
                    "zotero_item_key": paper["zotero_item_key"],
                    "zotero_note_key": paper["zotero_note_key"],
                    "schema_version": _safe_string(payload.get("schema_version")),
                    "extraction_status": extraction_status,
                    "title": paper["title"],
                    "doi": paper["doi"],
                    "journal": paper["journal"],
                    "year": paper["year"],
                    "retrieval_date": paper["retrieval_date"],
                    "compound_name": compound_name,
                    "compound_aliases": _to_csv_scalar(compound.get("compound_aliases", [])),
                    "compound_role": _safe_string(compound.get("compound_role")),
                    "smiles_raw": _safe_string(compound.get("smiles_raw")),
                    "inchi": _safe_string(compound.get("inchi")),
                    "inchikey": _safe_string(compound.get("inchikey")),
                    "formula": _safe_string(compound.get("formula")),
                    "molecular_weight_reported": _safe_number(compound.get("molecular_weight_reported")),
                    "charge_reported": _safe_number(compound.get("charge_reported")),
                    "boron_chemotype": _safe_string(compound.get("boron_chemotype")),
                    "boron_count_reported": _safe_number(compound.get("boron_count_reported")),
                    "boron_fraction_wt_reported": _safe_number(compound.get("boron_fraction_wt_reported")),
                    "delivery_modality": _safe_string(compound.get("delivery_modality")),
                    "target_name": _safe_string(compound.get("target_name")),
                    "species": _safe_string(compound.get("species")),
                    "cell_line": _safe_string(compound.get("cell_line")),
                    "tumor_model": _safe_string(compound.get("tumor_model")),
                    "subcellular_targeting": _safe_string(compound.get("subcellular_targeting")),
                    "tn_ratio": _safe_string(compound.get("tn_ratio")),
                    "boron_uptake_value": _safe_number(compound.get("boron_uptake_value")),
                    "boron_uptake_unit": _safe_string(compound.get("boron_uptake_unit")),
                    "efficacy_summary": _safe_string(compound.get("efficacy_summary")),
                    "toxicity_summary": _safe_string(compound.get("toxicity_summary")),
                    "dataset_candidate": _safe_string(compound.get("dataset_candidate")),
                    "docking_candidate": _safe_string(compound.get("docking_candidate")),
                    "priority": _safe_string(compound.get("priority")),
                    "evidence_note": _safe_string(compound.get("evidence_note")),
                    "synthesis_record_count": len(synthesis_records),
                }
            )

            for synthesis in synthesis_records:
                if not isinstance(synthesis, dict):
                    continue
                synthesis_rows.append(
                    {
                        "compound_id": compound_id,
                        "zotero_item_key": paper["zotero_item_key"],
                        "zotero_note_key": paper["zotero_note_key"],
                        "schema_version": _safe_string(payload.get("schema_version")),
                        "step_index": _safe_number(synthesis.get("step_index")),
                        "product_name": _safe_string(synthesis.get("product_name")),
                        "product_smiles": _safe_string(synthesis.get("product_smiles")),
                        "starting_materials": _to_csv_scalar(synthesis.get("starting_materials", [])),
                        "reagents": _to_csv_scalar(synthesis.get("reagents", [])),
                        "catalysts": _to_csv_scalar(synthesis.get("catalysts", [])),
                        "solvents": _to_csv_scalar(synthesis.get("solvents", [])),
                        "temperature": _safe_string(synthesis.get("temperature")),
                        "time": _safe_string(synthesis.get("time")),
                        "yield_percent": _safe_number(synthesis.get("yield_percent")),
                        "purification": _safe_string(synthesis.get("purification")),
                        "evidence_note": _safe_string(synthesis.get("evidence_note")),
                    }
                )

            training_row = {
                "compound_id": compound_id,
                "source": "zotero_literature",
                "source_id": paper["doi"] or paper["zotero_item_key"],
                "name": compound_name,
                "smiles_raw": _safe_string(compound.get("smiles_raw")),
                "smiles_std": "",
                "inchi": _safe_string(compound.get("inchi")),
                "inchikey": _safe_string(compound.get("inchikey")),
                "formula": _safe_string(compound.get("formula")),
                "molecular_weight": _safe_number(compound.get("molecular_weight_reported")),
                "boron_count": _safe_number(compound.get("boron_count_reported")),
                "boron_fraction_wt": _safe_number(compound.get("boron_fraction_wt_reported")),
                "charge": _safe_number(compound.get("charge_reported")),
                "target_name": _safe_string(compound.get("target_name")),
                "target_id": "",
                "activity_type": "boron_uptake" if compound.get("boron_uptake_value") not in (None, "", "unknown") else "",
                "activity_value": _safe_number(compound.get("boron_uptake_value")),
                "activity_unit": _safe_string(compound.get("boron_uptake_unit")),
                "assay_type": "literature_bnct",
                "species": _safe_string(compound.get("species")),
                "confidence_note": _safe_string(compound.get("evidence_note")),
                "curation_status": _curation_status(extraction_status),
                "retrieval_date": paper["retrieval_date"],
                "doi": paper["doi"],
                "journal": paper["journal"],
                "year": paper["year"],
                "delivery_modality": _safe_string(compound.get("delivery_modality")),
                "tumor_model": _safe_string(compound.get("tumor_model")),
                "cell_line": _safe_string(compound.get("cell_line")),
                "tn_ratio": _safe_string(compound.get("tn_ratio")),
                "boron_uptake_value": _safe_number(compound.get("boron_uptake_value")),
                "boron_uptake_unit": _safe_string(compound.get("boron_uptake_unit")),
                "efficacy_summary": _safe_string(compound.get("efficacy_summary")),
                "toxicity_summary": _safe_string(compound.get("toxicity_summary")),
                "dataset_candidate": _safe_string(compound.get("dataset_candidate")),
                "docking_candidate": _safe_string(compound.get("docking_candidate")),
                "priority": _safe_string(compound.get("priority")),
                "manual_or_ai": _manual_or_ai(extraction_status),
                "zotero_item_key": paper["zotero_item_key"],
                "zotero_note_key": paper["zotero_note_key"],
            }

            smiles_raw = training_row["smiles_raw"]
            if run_standardization and smiles_raw:
                try:
                    standardized = _standardize_smiles(smiles_raw)
                    training_row["smiles_std"] = standardized["smiles_std"]
                    training_row["formula"] = training_row["formula"] or standardized["formula"]
                    training_row["molecular_weight"] = standardized["molecular_weight"]
                    training_row["boron_count"] = standardized["boron_count"]
                    training_row["boron_fraction_wt"] = standardized["boron_fraction_wt"]
                    training_row["charge"] = standardized["charge"]
                except Exception as exc:
                    audit_rows.append(
                        {
                            "stage": "standardize_smiles",
                            "item_key": paper["zotero_item_key"],
                            "note_key": paper["zotero_note_key"],
                            "compound_id": compound_id,
                            "failure_reason": str(exc),
                            "raw_snippet": smiles_raw[:500],
                        }
                    )

            training_rows.append(training_row)

    return paper_rows, compound_rows, synthesis_rows, training_rows


def _frame_from_rows(rows: list[dict[str, Any]], columns: list[str]) -> pd.DataFrame:
    normalized_rows = [{column: _to_csv_scalar(row.get(column, "")) for column in columns} for row in rows]
    return pd.DataFrame(normalized_rows, columns=columns)


def _write_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, encoding="utf-8", quoting=csv.QUOTE_MINIMAL)


def process_zotero_export(
    input_path: Path,
    output_dir: Path,
    run_standardization: bool,
    schema_version: str,
) -> dict[str, Path]:
    """Process a Zotero JSON export into layered CSV outputs."""
    with input_path.open("r", encoding="utf-8") as handle:
        export_data = json.load(handle)

    audit_rows: list[dict[str, Any]] = []
    parsed_notes = iter_parsed_notes(export_data, schema_version=schema_version, audit_rows=audit_rows)
    paper_rows, compound_rows, synthesis_rows, training_rows = build_records(
        parsed_notes=parsed_notes,
        run_standardization=run_standardization,
        audit_rows=audit_rows,
    )

    timestamp_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_dir = output_dir / "00_Data" / "raw" / "literature_curations"
    interim_dir = output_dir / "00_Data" / "interim" / "literature_curations"
    processed_dir = output_dir / "00_Data" / "processed" / "literature_curations"
    audit_dir = output_dir / "audit"

    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_copy_path = raw_dir / f"{input_path.stem}_{timestamp_tag}{input_path.suffix}"
    shutil.copy2(input_path, raw_copy_path)

    paper_frame = _frame_from_rows(paper_rows, PAPER_COLUMNS)
    compound_frame = _frame_from_rows(compound_rows, COMPOUND_COLUMNS)
    synthesis_frame = _frame_from_rows(synthesis_rows, SYNTHESIS_COLUMNS)
    training_frame = _frame_from_rows(training_rows, TRAINING_COLUMNS)
    audit_frame = _frame_from_rows(audit_rows, AUDIT_COLUMNS)

    paper_path = interim_dir / f"bnct_papers_{timestamp_tag}.csv"
    compound_path = interim_dir / f"bnct_compound_records_{timestamp_tag}.csv"
    synthesis_path = interim_dir / f"bnct_synthesis_records_{timestamp_tag}.csv"
    training_path = processed_dir / f"bnct_training_compounds_{timestamp_tag}.csv"
    audit_path = audit_dir / f"zotero_bnct_extraction_audit_{timestamp_tag}.csv"

    _write_csv(paper_path, paper_frame)
    _write_csv(compound_path, compound_frame)
    _write_csv(synthesis_path, synthesis_frame)
    _write_csv(training_path, training_frame)
    _write_csv(audit_path, audit_frame)

    LOGGER.info(
        "Processed Zotero export: notes=%d papers=%d compounds=%d syntheses=%d training_rows=%d audit=%d",
        len(parsed_notes),
        len(paper_rows),
        len(compound_rows),
        len(synthesis_rows),
        len(training_rows),
        len(audit_rows),
    )

    return {
        "paper_csv": paper_path,
        "compound_csv": compound_path,
        "synthesis_csv": synthesis_path,
        "training_csv": training_path,
        "audit_csv": audit_path,
        "raw_copy": raw_copy_path,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser for Zotero BNCT extraction."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-zotero-json", required=True, help="Path to a Zotero JSON export.")
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Project root where 00_Data/{raw,interim,processed} and audit outputs will be written.",
    )
    parser.add_argument(
        "--run-standardization",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Run RDKit standardization for smiles_raw records before writing training CSV.",
    )
    parser.add_argument(
        "--schema-version",
        default=DEFAULT_SCHEMA_VERSION,
        help=f"Expected note schema version. Defaults to {DEFAULT_SCHEMA_VERSION}.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser


def main() -> int:
    """Run the Zotero BNCT extraction CLI."""
    parser = build_parser()
    args = parser.parse_args()
    configure_cli_logging(args.verbose)

    try:
        input_path = Path(args.input_zotero_json).expanduser().resolve()
        output_dir = Path(args.output_dir).expanduser().resolve()
        if not input_path.exists():
            raise FileNotFoundError(f"Input Zotero JSON does not exist: {input_path}")

        outputs = process_zotero_export(
            input_path=input_path,
            output_dir=output_dir,
            run_standardization=args.run_standardization,
            schema_version=args.schema_version,
        )
        for label, path in outputs.items():
            LOGGER.info("%s -> %s", label, path)
        return 0
    except Exception as exc:
        LOGGER.exception("Zotero BNCT extraction failed: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
