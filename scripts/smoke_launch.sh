#!/usr/bin/env bash
set -euo pipefail
URL="${URL:-http://127.0.0.1:8000}"
API_KEY="${VESPER_API_KEY:-${API_KEY:-}}"

echo "== health =="
curl -fsS "$URL/health" | head -c 500
echo

if [[ -n "$API_KEY" ]]; then
  echo "== authenticated lead create =="
  curl -fsS -X POST "$URL/revenue/leads" \
    -H "content-type: application/json" \
    -H "x-api-key: $API_KEY" \
    -d '{"name":"Smoke Test Co","industry":"audit"}' | head -c 800
  echo
else
  echo "skip write test (set VESPER_API_KEY)"
fi

echo "== landing =="
curl -fsSI "https://bobbylxwxtx.github.io/vesper-landing/" | head -3
echo "OK smoke finished"
