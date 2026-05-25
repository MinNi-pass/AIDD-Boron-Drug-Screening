#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
else
  PYTHON_BIN=""
fi

mkdir -p logs reports
LOG_FILE="logs/check_env.log"
exec > >(tee "$LOG_FILE") 2>&1

echo "===== [check_env] START ====="
echo "PWD: $(pwd)"
echo "DATE: $(date)"

echo
echo "===== Python ====="
if [ -n "$PYTHON_BIN" ]; then
  command -v "$PYTHON_BIN" || true
  "$PYTHON_BIN" --version || true
else
  echo "[MISSING] python or python3"
fi

echo
echo "===== Core Files ====="
FILES=(
  "requirements.txt"
  "environment.yml"
  "config.yaml"
  "scripts/run_pipeline.py"
  "src/curation/boron_analysis.py"
  "04_Screening_Pipeline/run_pipeline.py"
  "src/run_pipeline.py"
  "02_Docking/configs/gnina_boron.yaml"
)

for f in "${FILES[@]}"; do
  [ -f "$f" ] && echo "[OK] $f" || echo "[MISSING] $f"
done

echo
echo "===== Project Dirs ====="
DIRS=(
  "00_Data"
  "01_AI_Models"
  "02_Docking"
  "03_Boron_Analysis"
  "04_Screening_Pipeline"
  "05_Visualization"
  "06_Experiment_Records"
  "07_Docs"
  "08_Reports"
  "src"
  "scripts"
  "tests"
)

for d in "${DIRS[@]}"; do
  [ -d "$d" ] && echo "[OK] $d" || echo "[MISSING] $d"
done

echo
echo "===== Python Imports ====="
if [ -n "$PYTHON_BIN" ]; then
"$PYTHON_BIN" - <<'PY'
mods = ["yaml","json"]
opt = ["rdkit","torch","pandas","numpy"]

print("Core:")
for m in mods:
    try:
        __import__(m)
        print(f"[OK] {m}")
    except Exception as e:
        print(f"[FAIL] {m}: {e}")

print("\nOptional:")
for m in opt:
    try:
        __import__(m)
        print(f"[OK] {m}")
    except Exception as e:
        print(f"[WARN] {m}: {e}")
PY
else
  echo "[SKIP] Python import checks: no python interpreter found"
fi

echo
echo "===== Pipeline Entrypoints ====="
if [ -n "$PYTHON_BIN" ]; then
  "$PYTHON_BIN" scripts/run_pipeline.py --help || echo "[FAIL] scripts/run_pipeline"
  "$PYTHON_BIN" src/run_pipeline.py --help || echo "[FAIL] src/run_pipeline"
  "$PYTHON_BIN" 04_Screening_Pipeline/run_pipeline.py --help || echo "[FAIL] 04_pipeline"
else
  echo "[SKIP] Pipeline entrypoint checks: no python interpreter found"
fi

echo
echo "===== Boron Analysis ====="
if [ -n "$PYTHON_BIN" ]; then
  "$PYTHON_BIN" -m src.curation.boron_analysis --help || echo "[FAIL] boron_analysis"
else
  echo "[SKIP] Boron analysis check: no python interpreter found"
fi

echo
echo "===== Logs Check ====="
[ -f "logs/pipeline_state.json" ] && echo "[FOUND] pipeline_state.json" || echo "[INFO] no state yet"

echo "===== [check_env] END ====="
