#!/bin/sh
# Run the backend on this machine with the built web app. Use --skip-build to reuse backend/app/static.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
mkdir -p tmp

if [ -f tmp/local-server.pid ] && kill -0 "$(cat tmp/local-server.pid)" 2>/dev/null; then
  echo "Already running (pid $(cat tmp/local-server.pid)). Run scripts/stop-local.sh first." >&2
  exit 1
fi

if [ "$1" != "--skip-build" ]; then
  # Build the production image (Node runs only inside Docker) and copy the static files out
  docker compose build app
  docker rm -f tg-static >/dev/null 2>&1 || true
  docker create --name tg-static twiggy-genie-app >/dev/null
  rm -rf backend/app/static
  docker cp tg-static:/app/app/static backend/app/static
  docker rm tg-static >/dev/null
fi

cd backend
DATABASE_URL=sqlite:///./twiggy.db \
OLLAMA_BASE_URL=http://localhost:11434/v1 \
MCP_INTERNAL_URL=http://127.0.0.1:8000 \
SIMULATOR_MODE=demo \
APP_ENV=development \
nohup uv run uvicorn app.main:app --port 8000 > "$ROOT/tmp/local-server.log" 2>&1 &
echo $! > "$ROOT/tmp/local-server.pid"
echo "Started (pid $(cat "$ROOT/tmp/local-server.pid")) at http://localhost:8000, log: tmp/local-server.log"
