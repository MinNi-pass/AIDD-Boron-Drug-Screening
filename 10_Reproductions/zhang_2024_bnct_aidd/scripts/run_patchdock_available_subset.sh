#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="$(cd "${script_dir}/../../../" && pwd)"
work_dir="${repo_dir}/10_Reproductions/zhang_2024_bnct_aidd/docking/patchdock"

input_dir="${work_dir}/inputs"
output_root="${work_dir}/outputs/available_subset"
log_dir="${work_dir}/logs/available_subset"
summary="${work_dir}/outputs/available_subset_summary.csv"

mkdir -p "${output_root}" "${log_dir}"

command -v buildParams.pl >/dev/null
command -v patch_dock.Linux >/dev/null
command -v transOutput.pl >/dev/null

cat > "${summary}" <<'CSV'
receptor,ligand,patchdock_top_score,patchdock_top_penalty,patchdock_top_area,output_dir,status,note
CSV

receptors=(
  "6JMQ:6JMQ_protein_only.pdb"
  "3W32:3W32_protein_only.pdb"
  "6G6K:6G6K_protein_only.pdb"
)

ligands=(
  "1_4-BPA:ligand_1_4-BPA.pdb"
  "2_3-BPA:ligand_3-BPA.pdb"
  "3_18F-BPA:ligand_18F_BPA.pdb"
  "4_BSH:ligand_BSH.pdb"
  "9_CbDPA:ligand_CbDPA.pdb"
)

for receptor_item in "${receptors[@]}"; do
  receptor_name="${receptor_item%%:*}"
  receptor_file="${receptor_item#*:}"
  receptor_path="${input_dir}/${receptor_file}"

  for ligand_item in "${ligands[@]}"; do
    ligand_name="${ligand_item%%:*}"
    ligand_file="${ligand_item#*:}"
    ligand_path="${input_dir}/${ligand_file}"
    run_name="${receptor_name}_${ligand_name}"
    run_dir="${output_root}/${run_name}"
    mkdir -p "${run_dir}"

    if [[ ! -s "${receptor_path}" || ! -s "${ligand_path}" ]]; then
      echo "${receptor_name},${ligand_name},,,,'${run_dir}',failed,missing input" >> "${summary}"
      continue
    fi

    cp "${receptor_path}" "${run_dir}/receptor.pdb"
    cp "${ligand_path}" "${run_dir}/ligand.pdb"

    {
      echo "date_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
      echo "receptor=${receptor_path}"
      echo "ligand=${ligand_path}"
      echo "params=buildParams.pl receptor.pdb ligand.pdb 1.5 drug"
    } > "${log_dir}/${run_name}.commands.log"

    (
      cd "${run_dir}"
      buildParams.pl receptor.pdb ligand.pdb 1.5 drug > "${log_dir}/${run_name}.buildParams.log" 2>&1
      patch_dock.Linux params.txt output.txt > "${log_dir}/${run_name}.patchdock.log" 2>&1
      transOutput.pl output.txt 1 1 > "${log_dir}/${run_name}.transOutput.log" 2>&1
    )

    top_line="$(awk -F'|' '/^[[:space:]]*[0-9]+[[:space:]]*\\|/ {print; exit}' "${run_dir}/output.txt")"
    if [[ -n "${top_line}" ]]; then
      top_score="$(echo "${top_line}" | awk -F'|' '{gsub(/^[ \t]+|[ \t]+$/, "", $2); print $2}')"
      top_penalty="$(echo "${top_line}" | awk -F'|' '{gsub(/^[ \t]+|[ \t]+$/, "", $3); print $3}')"
      top_area="$(echo "${top_line}" | awk -F'|' '{gsub(/^[ \t]+|[ \t]+$/, "", $4); print $4}')"
      echo "${receptor_name},${ligand_name},${top_score},${top_penalty},${top_area},${run_dir},completed,top pose exported" >> "${summary}"
    else
      echo "${receptor_name},${ligand_name},,,${run_dir},failed,no score line parsed" >> "${summary}"
    fi
  done
done

echo "PatchDock available-subset batch completed: ${summary}"
