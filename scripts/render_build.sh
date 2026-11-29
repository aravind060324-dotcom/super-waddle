#!/usr/bin/env bash
# Render build: works whether Root Directory is repo root or backend/.
set -euo pipefail

if [[ -f backend/requirements.txt ]]; then
  ROOT="$(pwd)"
elif [[ -f requirements.txt && -d app ]]; then
  ROOT="$(cd .. && pwd)"
else
  echo "ERROR: cannot find project (expected repo root or backend/)" >&2
  pwd
  ls -la
  exit 1
fi

cd "$ROOT"
echo "Project root: $ROOT"
pip install -r requirements.txt
export PYTHONPATH="${ROOT}/backend"
echo "Building index..."
python scripts/ingest.py
