#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p logs
LOG_FILE="logs/check_docking_backend.log"
exec > >(tee "$LOG_FILE") 2>&1

echo "===== [check_docking_backend] START ====="

GNINA_PATH="$(command -v gnina 2>/dev/null || true)"
VINA_PATH="$(command -v vina 2>/dev/null || true)"

if [ -n "$GNINA_PATH" ]; then
    echo "[OK] gnina found: $GNINA_PATH"
    gnina --help | head -n 10 || true
elif [ -n "$VINA_PATH" ]; then
    echo "[WARN] gnina not found, fallback to vina: $VINA_PATH"
    vina --help | head -n 10 || true
else
    echo "[FAIL] neither gnina nor vina found"
fi

echo
echo "===== CUDA ====="
nvidia-smi || echo "[WARN] no GPU"

echo
echo "===== cuDNN search ====="
find /usr -name "libcudnn.so*" 2>/dev/null | head -n 10 || true

echo "===== [check_docking_backend] END ====="