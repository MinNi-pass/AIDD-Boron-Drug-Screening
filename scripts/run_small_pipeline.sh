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
LOG_FILE="logs/run_small_pipeline.log"
exec > >(tee "$LOG_FILE") 2>&1

echo "===== [run_small_pipeline] START ====="

INPUT="00_Data/raw/library.sdf"
CONFIG="config.yaml"
OUTPUT="08_Reports/pipeline_runs/smoke_test"

if [ -n "$PYTHON_BIN" ] && [ -f "$INPUT" ] && [ -f "$CONFIG" ]; then
    echo "[RUN] preprocess step"
    "$PYTHON_BIN" scripts/run_pipeline.py \
      --input "$INPUT" \
      --output "$OUTPUT" \
      --config "$CONFIG" \
      --step preprocess
else
    echo "[SKIP] missing python, input, or config"
    echo "Expected:"
    echo "  python or python3"
    echo "  $INPUT"
    echo "  $CONFIG"
fi

echo "===== [run_small_pipeline] END ====="
