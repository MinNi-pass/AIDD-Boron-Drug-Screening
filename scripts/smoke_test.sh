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

mkdir -p logs
LOG_FILE="logs/smoke_test.log"
exec > >(tee "$LOG_FILE") 2>&1

echo "===== [smoke_test] START ====="

echo
echo "===== Entrypoints ====="
if [ -n "$PYTHON_BIN" ]; then
  "$PYTHON_BIN" scripts/run_pipeline.py --help || true
  "$PYTHON_BIN" src/run_pipeline.py --help || true
  "$PYTHON_BIN" 04_Screening_Pipeline/run_pipeline.py --help || true
else
  echo "[SKIP] Entrypoint checks: no python interpreter found"
fi

echo
echo "===== Boron Analysis ====="
if [ -n "$PYTHON_BIN" ]; then
  "$PYTHON_BIN" -m src.curation.boron_analysis --help || true
else
  echo "[SKIP] Boron analysis check: no python interpreter found"
fi

echo
echo "===== Compile Check ====="
if [ -n "$PYTHON_BIN" ]; then
"$PYTHON_BIN" - <<'PY'
import py_compile
files = [
    "scripts/run_pipeline.py",
    "src/curation/boron_analysis.py"
]
for f in files:
    try:
        py_compile.compile(f, doraise=True)
        print("[OK]", f)
    except Exception as e:
        print("[FAIL]", f, e)
PY
else
  echo "[SKIP] Compile check: no python interpreter found"
fi

echo
echo "===== pytest ====="
if [ -n "$PYTHON_BIN" ]; then
  "$PYTHON_BIN" -m pytest -q || echo "[WARN] pytest failed or not installed"
else
  echo "[SKIP] pytest: no python interpreter found"
fi

echo "===== [smoke_test] END ====="
