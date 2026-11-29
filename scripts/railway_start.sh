#!/usr/bin/env bash
# Railway / container entrypoint. Index is baked at Docker build (hashing fallback).
# Set RAILWAY_REINGEST=true + EMBEDDING_API_KEY to rebuild dense vectors on boot.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/backend"
export APP_ENV="${APP_ENV:-production}"
export SERVE_FRONTEND="${SERVE_FRONTEND:-false}"

PORT="${PORT:-8000}"

if [[ "${RAILWAY_REINGEST:-false}" == "true" ]]; then
  echo "RAILWAY_REINGEST=true — rebuilding index..."
  python scripts/ingest.py
elif [[ ! -f data/index/active/children.json ]]; then
  echo "No active index — running ingest..."
  python scripts/ingest.py
else
  echo "Using existing active index at data/index/active/"
fi

echo "Starting uvicorn on 0.0.0.0:${PORT} (APP_ENV=${APP_ENV})"
cd "${ROOT}/backend"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --proxy-headers
