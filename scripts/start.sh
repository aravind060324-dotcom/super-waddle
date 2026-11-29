#!/usr/bin/env bash
# Production / staging API start (no --reload). Run from project root:
#   ./scripts/start.sh
#   ./scripts/start.sh --frontend
#
# Expects: venv, .env, data/index/active (or run ingest first).
# See docs/deploymentplan.md
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

SERVE_UI=0
SKIP_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --frontend|-ServeFrontend|-f) SERVE_UI=1 ;;
    --skip-install) SKIP_INSTALL=1 ;;
  esac
done

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

if [[ "$SKIP_INSTALL" -eq 0 ]]; then
  pip install -q -r backend/requirements.txt
fi

if [[ ! -f .env ]]; then
  echo ".env missing — copy .env.example and set production values" >&2
  exit 1
fi

# Export KEY=VALUE from .env (simple parser; skips blanks/comments)
while IFS= read -r line || [[ -n "$line" ]]; do
  line="${line#"${line%%[![:space:]]*}"}"
  [[ -z "$line" || "$line" == \#* ]] && continue
  [[ "$line" != *=* ]] && continue
  key="${line%%=*}"
  val="${line#*=}"
  key="${key%"${key##*[![:space:]]}"}"
  val="${val#"${val%%[![:space:]]*}"}"
  if [[ "${val}" == \"*\" && "${val}" == *\" ]]; then
    val="${val:1:-1}"
  fi
  export "$key=$val"
done < .env

if [[ "$SERVE_UI" -eq 1 ]]; then
  export SERVE_FRONTEND=true
  if [[ ! -f frontend/dist/index.html ]]; then
    echo "frontend/dist missing — building (same-origin)..."
    "$ROOT/scripts/build.sh"
  fi
fi

HOST="${API_HOST:-0.0.0.0}"
PORT="${API_PORT:-8000}"
export PYTHONPATH="$ROOT/backend"

echo "Starting API (APP_ENV=${APP_ENV:-development}) at http://${HOST}:${PORT} ..."
cd "$ROOT/backend"
exec python -m uvicorn app.main:app --host "$HOST" --port "$PORT" --proxy-headers
