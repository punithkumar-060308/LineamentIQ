#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "[LineamentIQ] Preparing Kachchh synthetic AOI & building frontend..."
if [ ! -d "frontend/dist" ]; then
  (cd frontend && npm run build)
fi

echo "[LineamentIQ] Launching LineamentIQ in Guided Demo Mode (?demo=true)..."
python3 run.py --demo
