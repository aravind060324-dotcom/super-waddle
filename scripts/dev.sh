#!/usr/bin/env bash
# Start API from project root:
#   ./scripts/dev.sh
#   ./scripts/dev.sh --frontend
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

FRONTEND=0
for arg in "$@"; do
  case "$arg" in
    --frontend|-Frontend|-f) FRONTEND=1 ;;
  esac
done

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r backend/requirements.txt

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example"
fi

export PYTHONPATH="$ROOT/backend"

if [[ "$FRONTEND" -eq 1 ]]; then
  (
    cd "$ROOT/frontend"
    if [[ ! -d node_modules ]]; then
      npm install
    fi
    npm run dev
  ) &
  echo "Frontend starting (Vite). UI: http://127.0.0.1:5173"
fi

echo "Starting API at http://127.0.0.1:8000 ..."
cd "$ROOT/backend"
exec python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
