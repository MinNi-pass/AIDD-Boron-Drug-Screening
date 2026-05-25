import argparse
import gzip
from pathlib import Path

import pandas as pd


TARGET_GENES = ["EGFR", "FOLR1", "SLC7A5"]
TARGET_GENE_ID_MAP = {
    "EGFR": "ENSG00000146648",
    "FOLR1": "ENSG00000110195",
    "SLC7A5": "ENSG00000103257",
}


def default_project_root() -> Path:
    # .../AIDD-Boron-Drug-Screening/04_Screening_Pipeline/target_screening/scripts/extract_tnbc_targets.py
    return Path(__file__).resolve().parents[3]


def parse_args() -> argparse.Namespace:
    project_root = default_project_root()
    parser = argparse.ArgumentParser(description="Extract TNBC target expression summary from TCGA matrices.")
    parser.add_argument(
        "--project-root",
        default=str(project_root),
        help="Project root path. Default resolves from script location.",
    )
    parser.add_argument(
        "--clinical-file",
        default="",
        help="Optional override for clinical matrix path.",
    )
    parser.add_argument(
        "--expr-file",
        default="",
        help="Optional override for expression matrix path.",
    )
    parser.add_argument(
        "--output-file",
        default="",
        help="Optional override for output CSV path.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=5000,
        help="Chunk size for scanning the expression matrix.",
    )
    return parser.parse_args()


def resolve_paths(args: argparse.Namespace) -> tuple[Path, Path, Path]:
    root = Path(args.project_root).resolve()
    clinical_default = root / "00_Data" / "target_screening" / "raw" / "tcga_clinical" / "TCGA.BRCA.sampleMap_BRCA_clinicalMatrix"
    expr_default = root / "00_Data" / "target_screening" / "raw" / "tcga_expression" / "tcga_RSEM_gene_tpm.gz"
    output_default = (
        root
        / "00_Data"
        / "target_screening"
        / "processed"
        / "merged_tables"
        / "TNBC_Target_Validation_Integrated.csv"
    )

    clinical_file = Path(args.clinical_file).resolve() if args.clinical_file else clinical_default
    expr_file = Path(args.expr_file).resolve() if args.expr_file else expr_default
    output_file = Path(args.output_file).resolve() if args.output_file else output_default
    return clinical_file, expr_file, output_file


def get_header(path: Path) -> list[str]:
    if path.suffix.lower() == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return f.readline().strip().split("\t")
    with path.open("r", encoding="utf-8") as f:
        return f.readline().strip().split("\t")


def iter_chunks(path: Path, usecols: list[int], chunk_size: int):
    read_kwargs = {}
    if path.suffix.lower() == ".gz":
        read_kwargs["compression"] = "gzip"
    return pd.read_csv(
        path,
        sep="\t",
        encoding="utf-8",
        usecols=usecols,
        index_col=0,
        chunksize=chunk_size,
        **read_kwargs,
    )


def classify_sample_columns(columns: list[str]) -> tuple[list[str], list[str]]:
    tumor_cols = []
    normal_cols = []
    for col in columns:
        parts = col.split("-")
        if len(parts) <= 3:
            continue
        sample_type = parts[3]
        if sample_type.startswith("01"):
            tumor_cols.append(col)
        elif sample_type.startswith("11"):
            normal_cols.append(col)
    return tumor_cols, normal_cols


def extract_target_rows(chunk: pd.DataFrame, gene_id_to_symbol: dict[str, str]) -> pd.DataFrame:
    normalized_ids = chunk.index.to_series().astype(str).str.split(".").str[0]
    matched_rows = normalized_ids[normalized_ids.isin(gene_id_to_symbol)].index
    if len(matched_rows) == 0:
        return pd.DataFrame()
    out = chunk.loc[matched_rows].copy()
    out.index = normalized_ids.loc[matched_rows].map(gene_id_to_symbol)
    return out


def run_pipeline(clinical_file: Path, expr_file: Path, output_csv: Path, chunk_size: int) -> None:
    print("=== TNBC target extraction ===")
    if not clinical_file.exists():
        raise FileNotFoundError(f"Clinical file not found: {clinical_file}")
    if not expr_file.exists():
        raise FileNotFoundError(f"Expression file not found: {expr_file}")

    print(f"[1/4] Clinical matrix: {clinical_file}")
    clinical_df = pd.read_csv(clinical_file, sep="\t", low_memory=False)
    er_col = "breast_carcinoma_estrogen_receptor_status"
    pr_col = "breast_carcinoma_progesterone_receptor_status"
    her2_col = "lab_proc_her2_neu_immunohistochemistry_receptor_status"
    required_cols = ["sampleID", er_col, pr_col, her2_col]
    missing = [c for c in required_cols if c not in clinical_df.columns]
    if missing:
        raise ValueError(f"Clinical matrix missing required columns: {missing}")

    tnbc_df = clinical_df[
        (clinical_df[er_col] == "Negative")
        & (clinical_df[pr_col] == "Negative")
        & (clinical_df[her2_col] == "Negative")
    ]
    tnbc_barcodes = set(tnbc_df["sampleID"].dropna().unique().tolist())
    if not tnbc_barcodes:
        raise ValueError("No TNBC sample barcodes found in clinical matrix.")
    print(f"      TNBC samples: {len(tnbc_barcodes)}")

    print(f"[2/4] Expression matrix: {expr_file}")
    header = get_header(expr_file)
    usecols = [0] + [i for i, col in enumerate(header) if col in tnbc_barcodes]
    selected_samples = [header[i] for i in usecols[1:]]
    if not selected_samples:
        raise ValueError("No overlap between TNBC sample IDs and expression matrix columns.")
    print(f"      Matched expression columns: {len(selected_samples)}")

    print("[3/4] Scan target genes")
    gene_id_to_symbol = {v: k for k, v in TARGET_GENE_ID_MAP.items()}
    extracted_rows = []
    for chunk in iter_chunks(expr_file, usecols, chunk_size):
        match = extract_target_rows(chunk, gene_id_to_symbol)
        if not match.empty:
            extracted_rows.append(match)
    if not extracted_rows:
        raise ValueError("Target genes not found in expression matrix by Ensembl IDs.")

    target_df = pd.concat(extracted_rows)
    target_df = target_df[~target_df.index.duplicated(keep="first")]
    target_df = target_df.reindex(TARGET_GENES)

    print("[4/4] Build summary and write output")
    abs_tpm_df = (2**target_df) - 0.001
    abs_tpm_df[abs_tpm_df < 0] = 0
    tumor_cols, normal_cols = classify_sample_columns(abs_tpm_df.columns.tolist())
    tumor_df = abs_tpm_df[tumor_cols]
    normal_df = abs_tpm_df[normal_cols]

    rows = []
    for gene in TARGET_GENES:
        med_t = tumor_df.loc[gene].median() if not tumor_df.empty and gene in tumor_df.index else float("nan")
        med_n = normal_df.loc[gene].median() if not normal_df.empty and gene in normal_df.index else 0.0
        ratio = med_t / med_n if pd.notna(med_t) and med_n > 0.01 else float("inf")
        rows.append(
            {
                "Target": gene,
                "TNBC Tumor Median TPM": round(float(med_t), 2) if pd.notna(med_t) else float("nan"),
                "Normal Median TPM": round(float(med_n), 2),
                "T/N Ratio": round(float(ratio), 2) if ratio != float("inf") else float("inf"),
            }
        )
    result_df = pd.DataFrame(rows)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(output_csv, index=False)
    print(f"Output written: {output_csv}")


def main() -> None:
    args = parse_args()
    clinical_file, expr_file, output_csv = resolve_paths(args)
    run_pipeline(
        clinical_file=clinical_file,
        expr_file=expr_file,
        output_csv=output_csv,
        chunk_size=args.chunk_size,
    )


if __name__ == "__main__":
    main()
