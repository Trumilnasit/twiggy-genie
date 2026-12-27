#!/bin/sh
# Start with: nohup sh scripts/run_full_eval.sh > evals_results/run3.log 2>&1 < /dev/null &
# Full eval: 40 intents + 8 injection cases on each local model, sequentially.
PORT=8767
ROOT=$(cd "$(dirname "$0")/.." && pwd)
DB=/tmp/twiggy_eval.db
rm -f "$DB"

curl -sf http://localhost:11434/api/version >/dev/null || {
  OLLAMA_KEEP_ALIVE=30m nohup /opt/homebrew/bin/ollama serve >/tmp/ollama_eval.log 2>&1 < /dev/null &
  sleep 5
}

cd "$ROOT/backend" || exit 1
DATABASE_URL="sqlite:///$DB" MCP_INTERNAL_URL="http://127.0.0.1:$PORT" \
OLLAMA_BASE_URL=http://localhost:11434/v1 SIMULATOR_MODE=demo APP_ENV=development \
  uv run uvicorn app.main:app --port "$PORT" < /dev/null &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT INT TERM

for _ in $(seq 60); do
  curl -sf "http://127.0.0.1:$PORT/health" >/dev/null && break
  sleep 1
done
curl -sf "http://127.0.0.1:$PORT/health" >/dev/null || { echo "server did not start"; exit 1; }

for model in local-qwen3-14b local-gpt-oss-20b; do
  echo "=== $model $(date) ==="
  uv run python -m app.evals.run_evals --models "$model" --injection --timeout 240 \
    --base-url "http://127.0.0.1:$PORT" < /dev/null
done
echo "=== done $(date) ==="
