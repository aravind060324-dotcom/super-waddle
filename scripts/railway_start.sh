#!/usr/bin/env bash
# Railway entrypoint. Do not crash the whole service if optional re-ingest fails.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/backend"
export APP_ENV="${APP_ENV:-production}"
export SERVE_FRONTEND="${SERVE_FRONTEND:-false}"

PORT="${PORT:-8000}"
# Docker/Railpack bake a hashing_local index; do not crash without OpenAI embeddings.
export ALLOW_FALLBACK_EMBEDDINGS="${ALLOW_FALLBACK_EMBEDDINGS:-true}"
# Allow Vercel UI without forcing exact CORS_ORIGINS (still overrideable).
export CORS_ORIGIN_REGEX="${CORS_ORIGIN_REGEX:-https://.*\\.vercel\\.app}"
# If Groq key missing, keep API up with extractive answers instead of crash-loop.
export ALLOW_OFFLINE_LLM="${ALLOW_OFFLINE_LLM:-true}"
export DISCLAIMER="${DISCLAIMER:-Facts-only. No investment advice.}"
# EMBEDDING_API_KEY on Railway often selects OpenAI and fails (quota). Prefer hashing
# unless an explicit re-ingest with OpenAI is requested.
if [[ "${RAILWAY_REINGEST:-false}" != "true" ]]; then
  export EMBEDDING_BACKEND="${EMBEDDING_BACKEND:-hashing_local}"
fi

run_ingest() {
  echo "Running ingest (EMBEDDING_BACKEND=${EMBEDDING_BACKEND:-auto})..."
  if python scripts/ingest.py; then
    echo "Ingest OK"
    return 0
  fi
  echo "WARN: ingest failed (check EMBEDDING_API_KEY / OpenAI credits)"
  return 1
}

if [[ "${RAILWAY_REINGEST:-false}" == "true" ]]; then
  run_ingest || true
elif [[ ! -f data/index/active/children.json ]]; then
  run_ingest || true
else
  echo "Using existing active index at data/index/active/"
fi

if [[ ! -f data/index/active/children.json ]]; then
  echo "ERROR: data/index/active/children.json missing — cannot serve /ask"
  exit 1
fi

echo "Starting uvicorn on 0.0.0.0:${PORT} (APP_ENV=${APP_ENV})"
cd "${ROOT}/backend"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --proxy-headers
