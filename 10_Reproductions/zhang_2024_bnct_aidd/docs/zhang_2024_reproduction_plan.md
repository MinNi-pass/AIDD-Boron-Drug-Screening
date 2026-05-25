# Zhang 2024 BNCT/AIDD Reproduction Plan

## Confirmed Inputs

- Paper: Zhang et al. 2024, *In silico assessments of the small molecular boron agents to pave the way for artificial intelligence-based boron neutron capture therapy*.
- Local PDF source: `E:\Zotero-新\zotero 缓冲\storage\6BV4TVPD\Zhang 等 - 2024 - In silico assessments of the small molecular boron agents to pave the way for artificial intelligenc.pdf`.
- WSL project root: `/mnt/g/WSL/shared/BNCT_AIDD/projects/zhang_2024_reproduction`.
- PatchDock commands verified in WSL PATH:
  - `patch_dock.Linux`
  - `buildParams.pl`
  - `transOutput.pl`
- GROMACS command verified in WSL PATH:
  - `gmx`

## Paper Parameters To Preserve

- Receptors:
  - `6JMQ`: SLC7A5/LAT1
  - `3W32`: EGFR
  - `6G6K`: CMYC
- PatchDock:
  - input format: PDB
  - complex type: `drug`
  - clustering RMSD: `1.5`
  - output metric: GSCS
- AutoDock 4:
  - 50 independent runs
  - Lamarckian genetic algorithm
  - population: 150
  - max energy evaluations: `2.5e7`
  - mutation rate: `0.02`
  - crossover rate: `0.80`
  - elitism: `1`
  - Solis and Wets local search max iterations: 300
- MD:
  - GROMACS 2020 in paper; local verified command is GROMACS 2024.4 CUDA
  - AMBER99SB-ILDN for protein
  - GAFF plus RESP for ligand
  - TIP3P water
  - 200 ns production
  - MMPBSA analysis required, but local `sobtop`, `acpype`, and `g_mmpbsa/gmx_MMPBSA` were not confirmed in the handoff.

## Ligand Manifest

The ligand mapping and Table 1 reference scores are stored in:

- `10_Reproductions/zhang_2024_bnct_aidd/manifests/ligand_manifest.csv`

Important status flags:

- Ligands 1, 2, 3, 4, and 9 have plausible local PDBQT files.
- Ligands 5, 6, and 8 have local files with suspicious name mismatches and must be structure-checked before use.
- Ligands 7, 10, and 11 are missing local input files.
- Ligand 7 is the top reported hit and is required before strict reproduction of the paper's MD stage.

## Current Execution Plan

1. Prepare the isolated repository folder `10_Reproductions/zhang_2024_bnct_aidd`.
2. Mirror any WSL runtime files under `/mnt/g/WSL/shared/BNCT_AIDD/projects/zhang_2024_reproduction`, but copy final audit-worthy outputs back into this isolated repository folder.
3. Download or stage receptor PDB files `6JMQ`, `3W32`, and `6G6K` into `data/raw/receptors`.
4. Copy or reconstruct only structure-checked ligand files under `data/raw/ligands`.
5. Convert only structure-checked ligands to PatchDock-compatible PDB files under `docking/patchdock/inputs`.
6. Run a PatchDock smoke test first with a real receptor-ligand pair, preferably `3W32` and ligand 1 (`4-BPA`) because both are already available locally.
7. Record all generated files, command lines, and failures in `audit/audit_report.md` before expanding to the full ligand set.

## Assumptions And Risks

- The local PDBQT ligand geometries are treated as existing user data; they are not assumed to be identical to the paper's Gaussian-optimized geometries.
- PatchDock requires PDB, so converting PDBQT to PDB is only a format preparation step and must not be reported as Gaussian reproduction.
- AutoDock and MD reproduction remain blocked until missing ligands and ligand parameterization tooling are resolved.
- Main repository pipeline steps `train`, `dock`, `analyze`, and `all` should not be run for this reproduction unless explicitly requested.
