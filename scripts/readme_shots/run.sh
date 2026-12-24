#!/usr/bin/env bash
# Retake the README screenshots from a throwaway demo gym (invented data, nothing real).
#   ./scripts/readme_shots/run.sh            → assets/screenshots/*.png and the boards in assets/readme/
# Needs: Python 3.10+ with requirements.txt installed (PYTHON=...), bun, node and Google Chrome.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY="${PYTHON:-python3}"
TMP="$(mktemp -d)"
trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$TMP"' EXIT

export UPLOAD_DIR="$TMP/uploads"
"$PY" scripts/readme_shots/seed.py "$TMP/demo.db"
export DATABASE_URL="sqlite:///$TMP/demo.db" TELEGRAM_OWNER_IDS=111 TELEGRAM_BOT_TOKEN= \
       WEB_COOKIE_SECURE=false WEB_DEV_LOGIN=true APP_BASE_URL=https://gym.example.com
"$PY" -m uvicorn app.api.main:app --port 8815 >"$TMP/api.log" 2>&1 &
(cd web && bun install --silent && exec bunx vite --port 5173 >"$TMP/web.log" 2>&1) &
for _ in $(seq 1 60); do
  curl -sf http://localhost:5173/ >/dev/null && curl -sf http://localhost:8815/health >/dev/null && break
  sleep 1
done
(cd scripts/readme_shots && npm install --silent \
  && node shoot.mjs ../../assets/screenshots \
  && node boards.mjs ../../assets/screenshots ../../assets/readme)
