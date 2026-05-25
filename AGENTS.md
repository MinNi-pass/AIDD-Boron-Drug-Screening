# AGENTS.md

## 1. Project Identity And Scientific Scope

This repository is a research-grade AIDD/CADD pipeline for boron-containing compounds and boron neutron capture therapy (BNCT)-oriented drug discovery.

Primary goals:

1. Build reproducible data pipelines for boron-containing molecules from public databases, licensed sources, and curated literature.
2. Standardize molecular structures, identifiers, metadata, target annotations, and assay records.
3. Support downstream tasks including boron compound filtering, BNCT-relevant target prioritization, activity data curation, descriptor generation, docking preparation, baseline modeling, candidate ranking, and scientific reporting.
4. Produce outputs that are understandable by both computational researchers and experimental collaborators.

This is a scientific software repository. Reproducibility, traceability, and conservative assumptions are mandatory.

Codex MUST strictly distinguish:

- documented literature evidence
- database records
- computational predictions
- hypothesis or design rationale
- conclusions requiring experimental validation

Codex MUST NOT describe docking scores, AI scores, similarity scores, expression signals, or a single bioinformatics result as direct evidence of therapeutic efficacy, BNCT effectiveness, or clinical translatability.

---

## 2. Current Repository Structure

This repository already uses an established project structure. Codex MUST inspect the existing repository before creating new directories or relocating files.

Current top-level functional directories include:

- `00_Data/`: raw, external, interim, processed, and target-screening datasets
- `01_AI_Models/`: model training, inference, checkpoints, and experiments
- `02_Docking/`: receptor preparation, ligand preparation, docking runs, and docking outputs
- `03_Boron_Analysis/`: boron-specific analysis and BNCT suitability assessment
- `04_Screening_Pipeline/`: integrated screening workflow components and compatibility entrypoints
- `05_Visualization/`: figures, dashboards, notebooks, templates, and visualization assets
- `06_Experiment_Records/`: experimental plans, protocols, validation records, and run logs
- `07_Docs/`: documentation, data dictionaries, literature notes, protocol documents, and methods
- `08_Reports/`: analysis reports, audit outputs, milestones, and publication-oriented outputs
- `09_PPT/`: presentation materials
- `10_Reproductions/`: reproduction attempts, external workflow replication, and reproduced artifacts
- `99_Archive/`: deprecated, legacy, or migrated materials that must not be silently deleted
- `audit/`: audit tables and traceability outputs
- `logs/`: runtime logs and pipeline state files
- `reports/`: generated or imported report outputs
- `scripts/`: authoritative executable entrypoints and utility scripts
- `src/`: reusable Python package modules
- `tests/`: unit tests, smoke tests, and regression tests

Codex MUST NOT create parallel replacements such as `data/`, `outputs/`, `environment/`, or a second pipeline root unless explicitly instructed.

For target screening, the fixed data flow is:

```text
00_Data/target_screening/raw
-> 00_Data/target_screening/processed
-> 00_Data/target_screening/final_candidates
```

New target-screening scripts, notebooks, logs, visualizations, records, documents, and presentation materials should follow the existing target-screening subdirectories when they are present.

---

## 3. Authoritative Execution Entrypoints

The authoritative integrated pipeline entrypoint is:

```bash
python scripts/run_pipeline.py
```

Additional entrypoints exist only for compatibility and must not become new sources of pipeline logic:

- `src/run_pipeline.py`
- `04_Screening_Pipeline/run_pipeline.py`

Codex MUST use `scripts/run_pipeline.py` for integrated workflow execution.

Codex MAY call public module-level CLI entrypoints for:

- help inspection
- import checks
- unit testing
- isolated smoke testing
- debugging a failing pipeline step
- validating newly added module functionality

Permitted example:

```bash
python -m src.curation.boron_analysis --help
```

Codex MUST NOT use internal module calls to bypass required pipeline dependencies, skip validation, change step order, or generate final project outputs without documented validation.

---

## 4. Pipeline Execution Rules

Supported steps:

| Step | Purpose | Minimum required input | Expected output | Default execution permission |
| --- | --- | --- | --- | --- |
| `preprocess` | Standardize and validate molecular records | Raw molecular input | Interim or cleaned molecular table | Allowed for smoke testing |
| `filter` | Apply boron and project-specific filters | Preprocessed dataset | Filtered candidate table | Allowed on small test data |
| `train` | Train or evaluate predictive models | Cleaned labeled dataset | Model artifacts and metrics | Run only when explicitly requested |
| `dock` | Prepare and dock candidate ligands | Receptor, ligand directory, docking config | Docking poses and scores | Run only when explicitly requested |
| `analyze` | Generate boron and BNCT-oriented analysis results | Processed dataset or docking output | Analysis report | Allowed only on existing outputs or small test data |
| `all` | Run complete workflow | Complete validated configuration | Full pipeline outputs | Run only when explicitly requested |

Step dependencies:

- `filter` requires validated output from `preprocess`.
- `train` requires a labeled cleaned dataset and an explicit split strategy.
- `dock` requires validated receptor input, prepared ligands, and confirmed backend compatibility.
- `analyze` requires existing processed data or completed upstream outputs.
- `all` requires explicit user instruction and a validated configuration.

Resume behavior:

- Pipeline state is stored in `logs/pipeline_state.json`.
- Codex MUST NOT delete, reset, or overwrite this file unless explicitly instructed.

---

## 5. Execution Permission Policy

Codex MAY run without additional permission:

- syntax checks
- import checks
- CLI `--help` checks
- unit tests relevant to modified code
- small-sample smoke tests for `preprocess`
- small-sample smoke tests for `filter`
- report-generation or `analyze` tests using existing small validated input data
- docking backend availability checks that do not run large ligand batches

Codex MUST obtain explicit instruction before running:

- full dataset preprocessing
- model training
- large-scale feature generation
- docking batches beyond a representative compatibility test
- full pipeline execution through `--step all`
- operations that overwrite scientific outputs or model artifacts

For docking troubleshooting tasks, Codex MAY run a representative compatibility test on up to 3 ligands only when the user has asked to debug or validate docking behavior.

---

## 6. Execution Layer Policy

The Python CLI `scripts/run_pipeline.py` is the authoritative scientific workflow entrypoint.

Shell scripts may be used as lightweight wrappers for:

- environment activation
- executable availability checks
- dependency validation
- small-batch smoke-test invocation
- reproducible command orchestration

Shell scripts MUST NOT:

- duplicate scientific transformation logic implemented in Python
- introduce an alternative pipeline step order
- silently change input paths, thresholds, backend selection, or output directories
- generate final scientific results without invoking the authoritative Python workflow

Execution environment:

- Prefer the environment in which the required dependencies have already been validated.
- Use WSL2 for Linux-only software or validated GNINA execution.
- Use Windows-native execution for existing validated Windows workflows when appropriate.
- Do not migrate execution environments without explaining the compatibility reason.
- Clearly distinguish Windows paths such as `F:\...` from Linux or WSL paths such as `/mnt/f/...`.

---

## 7. Configuration Policy

The authoritative configuration for a pipeline run is the YAML file explicitly supplied through:

```bash
python scripts/run_pipeline.py --config <path-to-config.yaml>
```

If no `--config` argument is supplied, Codex MUST inspect the CLI implementation and repository documentation before assuming a default configuration path.

Required configuration content depends on the requested step:

| Step | Required configuration fields |
| --- | --- |
| `preprocess` | input path, output path, molecular standardization settings |
| `filter` | processed input path, boron filter thresholds |
| `train` | target column, feature settings, split strategy, random seed |
| `dock` | receptor path, ligand directory, backend, docking parameters |
| `analyze` | analysis input path, report output path, BNCT-related thresholds |

Codex MUST NOT silently invent missing configuration values that materially affect scientific outputs.

For non-critical filesystem defaults, Codex MAY propose values clearly marked as proposed defaults.

Root-level `config.yaml` and any `configs/*.yaml` files must be treated according to how the current CLI and documentation actually load them. Do not assume that similarly named files are automatically merged.

---

## 8. Data Provenance And Schema Rules

Every curated or transformed dataset must preserve provenance.

Every transformed table should record, when available:

- source
- source identifier
- retrieval date
- transformation step
- version or hash
- query terms or retrieval endpoint
- raw download location
- transformation log

Every dataset written to processed or report-facing locations must have stable column names and either a README note, schema file, or data dictionary entry.

Preferred core columns for compound tables:

- `compound_id`
- `source`
- `source_id`
- `name`
- `smiles_raw`
- `smiles_std`
- `inchi`
- `inchikey`
- `formula`
- `molecular_weight`
- `boron_count`
- `boron_fraction_wt`
- `charge`
- `target_name`
- `target_id`
- `activity_type`
- `activity_value`
- `activity_unit`
- `assay_type`
- `species`
- `confidence_note`
- `curation_status`
- `retrieval_date`

Rules:

- Never overwrite raw source files.
- Write new derived files with versioned names, timestamped names, or explicit metadata.
- Do not silently drop failed records; log counts and reasons.
- Preserve relation operators in activity data, including `=`, `<`, `>`, `<=`, and `>=`.
- Never merge activity records across targets without clear target normalization.
- Prefer transparent target mapping tables over hidden name matching.

---

## 9. External Data Source Policy

For every externally acquired dataset or record, Codex MUST preserve:

- database or literature source
- accession identifier, DOI, PMID, ChEMBL ID, PubChem CID, DrugBank ID, or equivalent identifier where available
- retrieval date
- query terms or retrieval endpoint
- license or usage restriction note where relevant
- raw download location
- transformation log

Codex MUST NOT treat restricted or licensed datasets as freely redistributable outputs.

Literature-derived entries must be tagged as manually curated or literature-derived. Extracted facts should be stored separately from model-generated summaries. Citation metadata must be recorded for each manual record.

---

## 10. Boron Chemistry Preservation Rules

Treat boron-containing molecules as first-class objects.

Codex MUST NOT assume all cheminformatics toolchains handle boron correctly.

For boron-containing records, validate and preserve when feasible:

- raw structure representation
- standardized structure representation
- boron atom count
- valence
- aromaticity
- formal charge
- sanitization status
- InChI
- InChIKey
- source record ID

During structure standardization and format conversion, Codex MUST evaluate whether the molecule belongs to any of the following categories:

- boronic acids or boronate derivatives
- BPA-like amino acid boron compounds
- BSH or mercaptoundecahydrododecaborate derivatives
- carboranes
- boron clusters
- boron-containing conjugates
- nanoparticles or complex delivery systems represented by simplified structures

For these compounds:

- preserve the raw structure representation before standardization
- record sanitization failures separately
- do not discard unusual valence or charge records solely because a generic pipeline rejects them
- do not claim successful structural preparation unless boron atoms and formal charges are preserved after conversion
- flag complex clusters for manual review when standard cheminformatics validation is insufficient

When RDKit, OpenBabel, docking tools, or conversion tools fail, log the exact structure and failure reason.

---

## 11. BNCT Evidence And Interpretation Rules

All BNCT-related conclusions MUST be classified into one of the following evidence levels:

| Level | Evidence type | Permitted interpretation |
| --- | --- | --- |
| E0 | Hypothesis or design rationale only | Candidate concept only |
| E1 | In silico prediction, docking, AI ranking, descriptor-based filtering | Computationally prioritized candidate |
| E2 | In vitro boron uptake, binding, internalization, cytotoxicity, or neutron irradiation assay | Experimentally supported in vitro candidate |
| E3 | In vivo biodistribution, tumor boron concentration, tumor-to-normal ratio, pharmacokinetics, efficacy, or toxicity | Preclinical candidate with in vivo evidence |
| E4 | Clinical or formally translational evidence | Clinically relevant evidence |

Codex MUST NOT describe E0 or E1 candidates as validated BNCT drugs, effective therapeutic agents, or clinically translatable candidates without additional evidence.

For BNCT candidates, preserve or generate clearly labelled fields when evidence is available:

- `boron_count`
- `boron_fraction_wt`
- `boron_isotope_enrichment`
- `tumor_boron_concentration_ug_g`
- `normal_tissue_boron_concentration_ug_g`
- `blood_boron_concentration_ug_g`
- `tumor_to_normal_ratio`
- `tumor_to_blood_ratio`
- `uptake_timepoint_h`
- `irradiation_condition`
- `neutron_flux`
- `neutron_fluence`
- `biological_endpoint`
- `evidence_level`
- `evidence_source`
- `citation_id`

Rules:

- Concentration values MUST include units.
- Ratios MUST preserve the source tissue definitions.
- Neutron exposure data MUST distinguish flux from fluence.
- Missing experimental evidence MUST remain missing and MUST NOT be inferred from docking or AI scores.
- Target expression, molecular binding, cellular uptake, tissue enrichment, and therapeutic benefit are separate evidence layers and must not be collapsed into one claim.

---

## 12. Modeling And Evaluation Rules

Start with baseline models before advanced models.

Acceptable baselines include:

- random forest
- logistic or linear models where scientifically appropriate
- xgboost or lightgbm if already available
- simple transparent ranking heuristics

Every non-trivial modeling workflow must report:

- data source
- data cleaning rules
- leakage risks
- train/validation/test split strategy
- random seed
- feature definitions
- metrics
- uncertainty or confidence limits where feasible
- model applicability domain and limitations
- external validation plan where available

Rules:

- Prefer scaffold split, time-aware split, or target-aware split when relevant.
- Do not claim prospective utility from retrospective metrics alone.
- Save model config, random seed, train/validation/test sizes, feature definition, metrics, and model version.
- Do not modify core model training logic or evaluation assumptions without explaining the scientific impact.

---

## 13. Docking Backend And Compatibility Rules

Preferred backend:

1. GNINA is the preferred docking backend for routine candidate docking and CNN-based rescoring.

Conditional fallback:

2. AutoDock Vina may be used only when all of the following are true:
   - the ligand set has been demonstrated to retain valid boron atom representation throughout preparation
   - required atom typing is supported without manual coercion
   - a representative boron-containing test ligand completes preparation and docking successfully
   - the backend switch is explicitly recorded in the output report

Failure handling:

3. If GNINA is unavailable and Vina cannot be validated for the target boron-containing ligand set, Codex MUST stop the docking task and report the blocking compatibility issue.

Boron-specific prohibitions:

- Never replace boron atoms with carbon or generic atom types to force docking execution.
- Never rank boron-containing ligands using outputs generated from chemically invalid representations.
- Preserve original ligand structures, prepared structures, failed structures, and preparation logs.

GNINA-specific rules:

- Prefer CNN scoring outputs, especially `cnn_score` and `cnn_affinity`.
- Do not rank candidates only by classical affinity when valid GNINA CNN outputs are available.
- Flag possible out-of-domain risk for boron-containing ligands.

Before large-scale docking:

- Check executable availability.
- Validate receptor and ligand preparation.
- Run a small representative compatibility test.
- Save failed ligands and error messages.
- Keep protein preparation, ligand preparation, docking configuration, and docking result parsing separate.

---

## 14. Testing And Validation Requirements

Codex must add or update tests for any non-trivial code change.

Minimum expectations:

1. Unit tests for chemistry standardization functions.
2. Unit tests for boron filtering logic.
3. Schema tests for processed tables.
4. Smoke tests for CLI entrypoints.
5. Mocked tests for network-dependent APIs where practical.
6. Regression tests for previously fixed boron-specific failures.

Suggested commands:

```bash
python -m pytest -q
python -m pytest tests/test_smiles_standardization.py -q
python -m pytest tests/test_boron_filtering.py -q
python scripts/run_pipeline.py --help
```

For key scientific pipelines, prefer tests for:

- input file reading
- field completeness
- small-sample execution
- invalid input handling
- output format
- reproducibility
- command-line entrypoints

If tests cannot run, explain the exact blocker and provide the smallest next command or environment fix.

---

## 15. Environment And Dependency Policy

Before installing or upgrading dependencies, Codex MUST inspect the current environment when relevant:

- Python version
- conda or virtual environment
- CUDA and GPU availability when needed
- RDKit, OpenBabel, GNINA, Vina, PyTorch, and PyTorch Geometric versions when relevant
- executable availability for external tools

Codex MUST NOT install system dependencies automatically.

For compatibility-sensitive tools such as RDKit, OpenBabel, GNINA, AutoDock Vina, PyTorch, CUDA, and cuDNN:

- prefer version-compatible minimal changes
- do not upgrade core dependencies without explaining risk
- run the smallest validation command before relying on the tool
- provide offline, mirror, or manual installation alternatives when network download fails

---

## 16. Documentation And Protocol Files

For tasks involving data schema, BNCT evidence assessment, boron structure handling, docking validation, or model evaluation, Codex SHOULD read the corresponding protocol document in `07_Docs/` if it exists before making material changes.

Recommended protocol documents:

- `07_Docs/data_dictionary.md`
- `07_Docs/bnct_evidence_levels.md`
- `07_Docs/docking_validation_protocol.md`
- `07_Docs/boron_structure_handling.md`
- `07_Docs/model_evaluation_protocol.md`

If a needed protocol file does not exist, Codex may propose creating it, but should not block a small code fix solely because the protocol document is absent.

---

## 17. Notebook Policy

Prefer implementing reusable logic in `src/` and calling it from notebooks.

Notebook rules:

- Do not place critical pipeline logic only in notebooks.
- Notebook cells should be deterministic and ordered.
- Clear temporary exploratory cells before finalizing.
- Save notebook-derived outputs in the established project directories with provenance notes.

---

## 18. Safe-Change Policy

Codex MUST NOT delete user data files unless explicitly instructed.

Protected files and directories include:

- raw data
- processed datasets
- logs
- `logs/pipeline_state.json`
- model weights and checkpoints
- experiment records
- important configuration files
- literature exports
- paper materials

Before a large or risky change, Codex should recommend creating a Git branch or backup.

Codex should ask for human review before:

- changing data schema broadly
- changing model evaluation logic
- changing pipeline step order
- altering docking assumptions for boron atom handling
- introducing heavy dependencies
- migrating execution environments
- rewriting large modules

Large module rewrites are allowed only when the task requires it and the expected impact is explained first.

---

## 19. Required Completion Report

For code modification tasks, Codex should summarize:

1. What files changed.
2. What each changed file solves.
3. What tests or checks were run.
4. Whether validation passed.
5. What remains unverified.
6. The shortest useful next command.

For error diagnosis tasks, Codex should report:

1. Error judgment.
2. Most likely cause.
3. Step-by-step diagnostic commands.
4. Handling branches for different outcomes.
5. Success criteria.

For scientific planning tasks, Codex should report:

1. Feasibility conclusion.
2. Scientific question.
3. Technical route.
4. Key validation experiments.
5. Data analysis plan.
6. Risks and alternatives.
7. Potential paper, report, or project outputs.

Codex SHOULD generate or update an audit report only when the task materially affects:

- dataset composition
- molecular standardization rules
- boron filtering criteria
- model training or evaluation
- docking execution or ranking
- BNCT candidate prioritization
- externally reported numerical results

For minor code maintenance tasks, summarize changes and validation results in the task response without creating a new audit file.

---

## 20. Anti-Patterns To Avoid

Avoid:

- hidden manual edits
- silent exception swallowing
- hardcoded local absolute paths
- unlogged row dropping
- data leakage in evaluation
- unverified chemistry transformations
- claims without provenance
- automatically treating weak computational signals as biological validation
- giant single-file scripts when modular code is warranted
- duplicate directory systems that compete with the existing repository structure

---

## 21. Definition Of Done

A task is done when:

1. The code runs, or the failure point is clearly documented.
2. Outputs are reproducible.
3. Tests or smoke checks are added and executed where feasible.
4. Assumptions are stated.
5. Scientific claims are evidence-bounded.
6. The change is understandable to a future researcher.
