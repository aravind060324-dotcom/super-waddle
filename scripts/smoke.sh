#!/usr/bin/env bash
# Go-live smoke (deploymentplan §6.5). Run with API already up:
#   ./scripts/smoke.sh
#   ./scripts/smoke.sh http://127.0.0.1:8000
set -euo pipefail
BASE="${1:-http://127.0.0.1:8000}"
BASE="${BASE%/}"

echo "Smoke against $BASE"

health="$(curl -sf "$BASE/health")"
echo "$health" | grep -q '"api":"ok"'
echo "$health" | grep -q '"index":"ready"'
echo "OK  health api=ok index=ready"

factual="$(curl -sf -X POST "$BASE/ask" -H "Content-Type: application/json" \
  -d '{"text":"What is the expense ratio of HDFC Large Cap Fund Direct Growth?","thread_id":"smoke"}')"
echo "$factual" | grep -q '"type":"answer"'
echo "$factual" | grep -q 'Last updated from sources:'
echo "OK  factual → answer + footer"

advisory="$(curl -sf -X POST "$BASE/ask" -H "Content-Type: application/json" \
  -d '{"text":"Should I invest in HDFC Mid Cap?"}')"
echo "$advisory" | grep -q '"type":"refusal"'
echo "OK  advisory → refusal"

perf="$(curl -sf -X POST "$BASE/ask" -H "Content-Type: application/json" \
  -d '{"text":"What were 5-year returns of HDFC Large Cap?"}')"
echo "$perf" | grep -q '"type":"performance_link"'
echo "OK  performance → performance_link"

echo "All smoke checks passed."
