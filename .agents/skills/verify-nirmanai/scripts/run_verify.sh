#!/usr/bin/env bash
# Build the UI, serve it from one FastAPI process with no API keys, and drive the full flow in Chromium.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
PORT="${NIRMAN_PORT:-8765}"
OUT="${NIRMAN_OUT:-/tmp/nirmanai-verify-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"
cd "$ROOT"

if curl -sf "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then
  echo "Port $PORT is already serving; set NIRMAN_PORT to a free port." >&2; exit 1
fi

(cd frontend && npm ci --silent && npm run build) >"$OUT/build.log" 2>&1 || { tail -20 "$OUT/build.log"; exit 1; }

env -u SAM_API_KEY -u HIGHERGOV_API_KEY -u REDUCTO_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u GEMINI_API_KEY \
  NIRMANAI_DB="$OUT/verify.db" FRONTEND_DIST="$ROOT/frontend/dist" \
  .venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port "$PORT" >"$OUT/server.log" 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT

for _ in $(seq 50); do curl -sf "http://127.0.0.1:$PORT/api/health" >/dev/null && break; sleep 0.2; done

.venv/bin/python "$(dirname "$0")/verify_flow.py" "http://127.0.0.1:$PORT" "$OUT"
echo "Evidence: $OUT"
