#!/usr/bin/env bash
# Render start: works whether Root Directory is repo root or backend/.
set -euo pipefail

if [[ -d backend/app ]]; then
  ROOT="$(pwd)"
elif [[ -d app && -f main.py ]]; then
  ROOT="$(cd .. && pwd)"
else
  echo "ERROR: cannot locate project root" >&2
  exit 1
fi

export PYTHONPATH="${ROOT}/backend"
export APP_ENV="${APP_ENV:-production}"
export SERVE_FRONTEND="${SERVE_FRONTEND:-false}"
PORT="${PORT:-8000}"

cd "$ROOT"
if [[ "${RENDER_REINGEST:-false}" == "true" ]] || [[ ! -f data/index/active/children.json ]]; then
  echo "Running ingest..."
  python scripts/ingest.py
fi

cd "${ROOT}/backend"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --proxy-headers
