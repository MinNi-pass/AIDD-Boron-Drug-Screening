"""Project-local registry for scientific skills used by the BNCT pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROJECT_SKILLS_DIR = PROJECT_ROOT / "Skills"


@dataclass(frozen=True)
class SkillSpec:
    """Describe one project-local skill and where it belongs in the pipeline."""

    name: str
    purpose: str
    pipeline_stage: str
    recommended_order: int


SKILL_SPECS: tuple[SkillSpec, ...] = (
    SkillSpec("database-lookup", "Cross-source compound, target, and assay retrieval.", "data_ingestion", 1),
    SkillSpec("bioservices", "Programmatic integration across UniProt, KEGG, ChEMBL, and related services.", "data_ingestion", 2),
    SkillSpec("paper-lookup", "Focused paper lookup for BNCT, boron chemotypes, and target evidence.", "literature", 3),
    SkillSpec("literature-review", "Structured literature synthesis for BNCT evidence review.", "literature", 4),
    SkillSpec("citation-management", "Citation validation and BibTeX/reference normalization.", "literature", 5),
    SkillSpec("pyzotero", "Zotero-backed reference library synchronization and export.", "literature", 6),
    SkillSpec("datamol", "Default molecular loading, standardization, descriptor, and boron-filter workflows.", "chemistry", 7),
    SkillSpec("rdkit", "Advanced boron-aware sanitization, descriptors, fingerprints, and structure checks.", "chemistry", 8),
    SkillSpec("medchem", "Medicinal-chemistry rules, alerts, and compound triage filters.", "filtering", 9),
    SkillSpec("pytdc", "Benchmark datasets, scaffold splits, and therapeutic ML tasks.", "modeling", 10),
    SkillSpec("deepchem", "Baseline molecular featurization and property-prediction experiments.", "modeling", 11),
    SkillSpec("torch-geometric", "Primary graph-learning runtime for the current GNN training path.", "modeling", 12),
    SkillSpec("torchdrug", "Custom drug/protein graph modeling beyond the baseline trainer.", "modeling", 13),
    SkillSpec("diffdock", "Diffusion docking for pose generation or cross-checking gnina outputs.", "docking", 14),
    SkillSpec("molecular-dynamics", "Post-docking stability assessment for shortlisted boron ligands.", "dynamics", 15),
    SkillSpec("scientific-visualization", "Publication-ready figures for screening, docking, and BNCT analyses.", "reporting", 16),
    SkillSpec("scientific-schematics", "Pipeline schematics and docking/BNCT workflow diagrams.", "reporting", 17),
    SkillSpec("scientific-writing", "Manuscript-style scientific reporting for the project outputs.", "reporting", 18),
    SkillSpec("scientific-slides", "Slide deck generation for lab updates and project presentations.", "reporting", 19),
)

SKILLS_BY_STEP: dict[str, tuple[str, ...]] = {
    "preprocess": ("database-lookup", "bioservices", "datamol", "rdkit"),
    "filter": ("datamol", "rdkit", "medchem"),
    "train": ("pytdc", "deepchem", "torch-geometric", "torchdrug"),
    "dock": ("rdkit", "datamol", "diffdock"),
    "analyze": ("rdkit", "datamol", "medchem", "scientific-visualization"),
    "report": (
        "paper-lookup",
        "literature-review",
        "citation-management",
        "pyzotero",
        "scientific-schematics",
        "scientific-writing",
        "scientific-slides",
    ),
}


def list_skill_specs() -> tuple[SkillSpec, ...]:
    """Return the immutable project skill registry."""

    return SKILL_SPECS


def recommended_skill_sequence() -> tuple[str, ...]:
    """Return the preferred end-to-end activation sequence."""

    ordered = sorted(SKILL_SPECS, key=lambda spec: spec.recommended_order)
    return tuple(spec.name for spec in ordered)


def get_skill_names_for_step(step: str) -> tuple[str, ...]:
    """Return the skills expected for a pipeline step."""

    return SKILLS_BY_STEP.get(step, ())


def inspect_project_skills(
    skills_dir: Path = DEFAULT_PROJECT_SKILLS_DIR,
    skill_names: Iterable[str] | None = None,
) -> list[dict[str, str | bool]]:
    """Inspect project-local skill directories and their SKILL.md presence."""

    selected = set(skill_names) if skill_names is not None else {spec.name for spec in SKILL_SPECS}
    records: list[dict[str, str | bool]] = []
    for spec in sorted(SKILL_SPECS, key=lambda item: item.recommended_order):
        if spec.name not in selected:
            continue
        skill_dir = skills_dir / spec.name
        skill_md = skill_dir / "SKILL.md"
        records.append(
            {
                "skill": spec.name,
                "installed": skill_dir.exists(),
                "has_skill_md": skill_md.exists(),
                "path": str(skill_dir),
                "pipeline_stage": spec.pipeline_stage,
            }
        )
    return records


def validate_project_skills(
    skill_names: Iterable[str],
    skills_dir: Path = DEFAULT_PROJECT_SKILLS_DIR,
) -> list[dict[str, str | bool]]:
    """Validate that required skills are installed and structurally complete."""

    records = inspect_project_skills(skills_dir=skills_dir, skill_names=skill_names)
    missing = [record["skill"] for record in records if not bool(record["installed"])]
    incomplete = [record["skill"] for record in records if bool(record["installed"]) and not bool(record["has_skill_md"])]

    if missing or incomplete:
        problems: list[str] = []
        if missing:
            problems.append(f"missing directories: {', '.join(sorted(str(name) for name in missing))}")
        if incomplete:
            problems.append(f"missing SKILL.md: {', '.join(sorted(str(name) for name in incomplete))}")
        raise FileNotFoundError(
            f"Project skills validation failed under {skills_dir}: " + "; ".join(problems)
        )

    return records
