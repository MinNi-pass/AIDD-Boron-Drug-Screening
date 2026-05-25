# Zhang 2024 BNCT/AIDD Reproduction

This folder isolates all Zhang 2024 reproduction inputs, derived data, docking outputs, MD preparation files, logs, and audit notes from the main AIDD pipeline.

## Scope

Paper:

- Zhang et al. 2024, *In silico assessments of the small molecular boron agents to pave the way for artificial intelligence-based boron neutron capture therapy*.

Purpose:

- Reproduce and audit the paper-specific BNCT/AIDD workflow without mixing temporary or paper-derived files into the main project data, docking, model, or report directories.

## Directory Layout

```text
10_Reproductions/zhang_2024_bnct_aidd/
├─ README.md
├─ manifests/
│  └─ ligand_manifest.csv
├─ data/
│  ├─ raw/
│  │  ├─ papers/
│  │  ├─ receptors/
│  │  └─ ligands/
│  ├─ interim/
│  └─ processed/
├─ docking/
│  ├─ patchdock/
│  │  ├─ inputs/
│  │  ├─ outputs/
│  │  └─ logs/
│  └─ autodock4/
│     ├─ inputs/
│     ├─ outputs/
│     └─ logs/
├─ md/
│  └─ gromacs/
│     ├─ inputs/
│     ├─ outputs/
│     └─ logs/
├─ docs/
│  └─ zhang_2024_reproduction_plan.md
├─ scripts/
└─ audit/
   └─ audit_report.md
```

## Isolation Rules

- Keep paper-specific receptor, ligand, docking, and MD files inside this folder.
- Do not write Zhang 2024 reproduction outputs into `00_Data`, `02_Docking`, `03_Boron_Analysis`, or `08_Reports` unless explicitly promoting a validated artifact back into the main project.
- Do not run the main project steps `train`, `dock`, `analyze`, or `all` for this reproduction unless explicitly requested.
- Preserve raw downloaded or copied structures under `data/raw/`.
- Write converted or cleaned structures under `data/interim/` or task-specific `docking/*/inputs/`.
- Record every command, source file, conversion, and failure in `audit/audit_report.md`.

## Current Status

- Literature-derived ligand mapping has been initialized in `manifests/ligand_manifest.csv`.
- The reproduction plan has been initialized in `docs/zhang_2024_reproduction_plan.md`.
- Real reproduction execution is paused until user confirmation.
