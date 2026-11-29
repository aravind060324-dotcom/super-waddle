#!/usr/bin/env bash
# Build production frontend (Vite → frontend/dist). Run from project root:
#   ./scripts/build.sh
#   VITE_API_BASE=https://api.example.com ./scripts/build.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/frontend"

if [[ ! -d node_modules ]]; then
  echo "Installing frontend dependencies..."
  if [[ -f package-lock.json ]]; then
    npm ci
  else
    npm install
  fi
fi

if [[ -n "${VITE_API_BASE:-}" ]]; then
  echo "VITE_API_BASE=$VITE_API_BASE"
else
  echo "VITE_API_BASE unset (same-origin relative /ask)"
fi

echo "Building frontend..."
npm run build

test -f dist/index.html || { echo "Build failed: frontend/dist/index.html missing"; exit 1; }
echo "OK — frontend/dist ready"
