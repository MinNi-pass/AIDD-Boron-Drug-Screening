# BNCT Boron Screening Skills Usage

## Project Policy

- Project-local skill root: `Skills/`
- Runtime registry: `src/pipeline/skill_registry.py`
- Main pipeline entry: `scripts/run_pipeline.py -> src.pipeline.runner`
- Boron-aware docking path: `src.pipeline.gnina_workflow.py`
- Target screening data flow: `00_Data/target_screening/raw -> processed -> final_candidates`
- PPT output root: `09_PPT/target_screening`

## Recommended Call Order

1. `database-lookup` -> `bioservices`
2. `paper-lookup` -> `literature-review` -> `citation-management` -> `pyzotero`
3. `datamol` -> `rdkit` -> `medchem`
4. `pytdc` -> `deepchem` -> `torch-geometric` -> `torchdrug`
5. `diffdock` -> `gnina` CNN rescoring
6. `molecular-dynamics`
7. `scientific-visualization` -> `scientific-schematics` -> `scientific-writing` -> `scientific-slides`

## Skill Map

| Skill | Primary use | Pipeline call position |
| --- | --- | --- |
| `rdkit` | Advanced boron-aware parsing, sanitization, descriptors, substructure checks | `preprocess`, `filter`, `analyze`, ligand generation before docking |
| `datamol` | Fast standardization, descriptor and fingerprint workflows | `preprocess`, `filter`, `analyze` |
| `medchem` | Drug-likeness, alert rules, triage filters | `filter`, post-analysis prioritization |
| `database-lookup` | PubChem/ChEMBL/DrugBank style API aggregation | upstream ingestion before `preprocess` |
| `bioservices` | Cross-database target and ID normalization | upstream ingestion before `preprocess` |
| `paper-lookup` | BNCT and boron-delivery paper retrieval | evidence gathering before target ranking and reporting |
| `literature-review` | Structured review synthesis | target rationale and report drafting |
| `citation-management` | Citation verification and BibTeX hygiene | manuscript/report assembly |
| `pyzotero` | Zotero library sync/export | literature curation and bibliography handoff |
| `scientific-writing` | Manuscript-grade prose and methods/results sections | `07_Docs`, `08_Reports/publications` |
| `scientific-slides` | Talk deck and milestone presentation output | `08_Reports`, milestone/meeting decks |
| `scientific-schematics` | Workflow diagrams and BNCT mechanism schematics | `07_Docs/specs`, `05_Visualization/templates` |
| `scientific-visualization` | Publication-ready plots and multi-panel figures | `05_Visualization`, analysis result figures |
| `deepchem` | Baseline molecular ML and featurization | `train` step baseline experiments |
| `torchdrug` | Custom graph and drug-protein modeling | advanced modeling after baseline |
| `torch-geometric` | Current in-repo GNN training dependency | `train` step runtime |
| `pytdc` | Benchmark datasets and scaffold split strategy | dataset setup before `train` |
| `diffdock` | Pose generation/cross-checking for docking | optional pre-gnina pose proposal |
| `molecular-dynamics` | Post-docking stability validation | shortlist validation after docking |

## Pipeline Integration Notes

### `boron_analysis.py`
- Source module: `src/curation/boron_analysis.py`
- Pipeline binding: `src.pipeline.runner.run_analyze_step`
- Skill context: `rdkit` + `datamol` for boron-aware molecular descriptors, `medchem` for prioritization, `scientific-visualization` for downstream reporting.

### Docking
- Primary production docking remains `gnina` when available.
- The main pipeline now renders a run-specific `gnina_pipeline_config.yaml` and executes CNN-first ranking.
- Ranking priority: `cnn_score` -> `cnn_affinity` -> `minimized_affinity`.
- Boron ligands are retained and warnings include `boron_ligand` and `possible_ood_risk`.

### OOD Risk Policy
- Any ligand heuristically identified as boron-containing is kept in the docking set.
- Docking outputs must preserve `warning` fields instead of silently filtering these ligands.
- Final merged candidate tables combine docking warnings with `boron_load_risk_flag` from `boron_analysis.py`.

## Practical Sequence For This Repository

1. Ingest and normalize compound/target evidence with `database-lookup` and `bioservices`.
2. Standardize molecules and compute boron-aware features with `datamol` then `rdkit`.
3. Apply `medchem` rules before modeling.
4. Use `pytdc` for split strategy, `deepchem` for baselines, `torch-geometric` and `torchdrug` for graph models.
5. Run docking with `diffdock` optionally for pose proposal, then `gnina` CNN rescoring as the ranking source of truth.
6. Run `src/curation/boron_analysis.py` and merge its outputs into final candidate ranking.
7. Generate figures, schematics, manuscript text, and slides with the reporting skills.

## Target Screening Stage (Current Migration Baseline)

1. Put new source tables into `00_Data/target_screening/raw/tcga_expression` and `00_Data/target_screening/raw/tcga_clinical`.
2. Run `04_Screening_Pipeline/target_screening/scripts/extract_tnbc_targets.py` to generate merged target summary.
3. Write intermediate outputs to `00_Data/target_screening/processed/merged_tables`.
4. Store reviewed target lists in `00_Data/target_screening/final_candidates/tables` and summaries in `final_candidates/summaries`.
5. Save target-screening slide decks to `09_PPT/target_screening` instead of mixing with technical data files.
