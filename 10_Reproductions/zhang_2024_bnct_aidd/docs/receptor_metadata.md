# Receptor Metadata Check

Generated during Zhang 2024 BNCT/AIDD reproduction setup.

## RCSB/PDB Entries

| PDB ID | Paper target | Header/title check | Method | Resolution | Notes |
| --- | --- | --- | --- | --- | --- |
| 6JMQ | SLC7A5/LAT1 | LAT1-CD98HC complex bound to MEM-108 Fab; includes SLC7A5/LAT1 and SLC3A2/CD98HC chains | Electron microscopy | 3.31 A | Matches paper target, but contains antibody chains; receptor preparation must define retained chains explicitly. |
| 3W32 | EGFR | EGFR kinase domain complexed with compound 20A | X-ray diffraction | 1.80 A | Matches paper target; local `3W32.pdb` already existed and was copied into this isolated reproduction folder. |
| 6G6K | CMYC | Human MYC:MAX bHLHZ complex | X-ray diffraction | 1.35 A | Matches paper target as MYC/CMYC complex; contains MAX partner chains. |

## Verification Sources

- Local PDB headers in `data/raw/receptors/`.
- RCSB core entry API checked with the local `life-science-research:rcsb-pdb-skill`.

## Reproduction Caution

The paper says solvent impurities, co-crystallized molecules and waters were manually removed. For this repository reproduction, raw PDB files are preserved under `data/raw/receptors/`, while prepared receptors should be written under `data/interim/receptors_prepared/` or docking-specific input folders.
