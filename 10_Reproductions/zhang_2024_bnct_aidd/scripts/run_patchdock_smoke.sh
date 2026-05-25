#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="$(cd "${script_dir}/../../../" && pwd)"
work_dir="${repo_dir}/10_Reproductions/zhang_2024_bnct_aidd/docking/patchdock"

input_dir="${work_dir}/inputs"
output_dir="${work_dir}/outputs/smoke_3w32_ligand1_4bpa"
log_dir="${work_dir}/logs"

mkdir -p "${output_dir}" "${log_dir}"

receptor="${input_dir}/3W32_protein_only.pdb"
ligand="${input_dir}/ligand_1_4-BPA.pdb"

if [[ ! -s "${receptor}" ]]; then
  echo "Missing receptor input: ${receptor}" >&2
  exit 2
fi

if [[ ! -s "${ligand}" ]]; then
  echo "Missing ligand input: ${ligand}" >&2
  exit 2
fi

command -v buildParams.pl >/dev/null
command -v patch_dock.Linux >/dev/null
command -v transOutput.pl >/dev/null

cd "${output_dir}"

cp "${receptor}" receptor.pdb
cp "${ligand}" ligand.pdb

{
  echo "PatchDock smoke test"
  echo "date_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "receptor=${receptor}"
  echo "ligand=${ligand}"
  echo "params=buildParams.pl receptor.pdb ligand.pdb 1.5 drug"
} > "${log_dir}/smoke_3w32_ligand1_4bpa.commands.log"

buildParams.pl receptor.pdb ligand.pdb 1.5 drug > "${log_dir}/smoke_3w32_ligand1_4bpa.buildParams.log" 2>&1
patch_dock.Linux params.txt output.txt > "${log_dir}/smoke_3w32_ligand1_4bpa.patchdock.log" 2>&1
transOutput.pl output.txt 1 1 > "${log_dir}/smoke_3w32_ligand1_4bpa.transOutput.log" 2>&1

ls -lh params.txt output.txt output.txt.1.pdb > "${log_dir}/smoke_3w32_ligand1_4bpa.outputs.log"
head -n 20 output.txt > "${log_dir}/smoke_3w32_ligand1_4bpa.output_head.txt"

echo "PatchDock smoke test completed: ${output_dir}"
