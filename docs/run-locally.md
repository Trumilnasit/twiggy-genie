# Run Twiggy Genie locally

Two ways to run it. Both use your local Ollama models.

## Quick start (recommended, Mode B)
```bash
cd "/Users/trnasit2501/AI Engineering/twiggy-genie"
scripts/run-local.sh        # builds the web app in Docker, starts the backend on http://localhost:8000
scripts/run-local.sh --skip-build   # reuse the existing backend/app/static
scripts/stop-local.sh       # stop it
```
Log: `tmp/local-server.log`. Needs Ollama running locally. No Ollama change required. Details of Mode B are in section 3.

## 1. Prerequisites
- Docker (Rancher Desktop) running.
- Ollama running, with both models pulled: `ollama pull qwen3:14b` and `ollama pull gpt-oss:20b`.
- **Docker mode only:** the app container must reach Ollama on your Mac. By default Ollama listens on `127.0.0.1` only, and containers cannot connect to that (verified: `Connection refused` from a container to `host.docker.internal:11434`). Fix, pick one:
  - Stop Ollama, then run `OLLAMA_HOST=0.0.0.0:11434 ollama serve`.
  - Or run `launchctl setenv OLLAMA_HOST 0.0.0.0` and restart the Ollama app.
  - Test: `docker run --rm --add-host=host.docker.internal:host-gateway node:22-alpine wget -qO- -T 5 http://host.docker.internal:11434/api/version` should print a version. (Not tested here with `0.0.0.0`, because Ollama could not be restarted during the eval run.)
  - If you do not want to change Ollama, use **Mode B** below.

## 2. Mode A: everything in Docker
```bash
cd "/Users/trnasit2501/AI Engineering/twiggy-genie"
cp -n .env.example .env
docker compose up -d --build
```
The first build takes a few minutes (it compiles the React app inside Docker).

| URL | What |
|---|---|
| http://localhost:8000 | The web app |
| http://localhost:8000/health | Status, database, per-model state |
| http://localhost:8000/docs | REST API docs |
| http://localhost:8000/mcp | MCP endpoint (needs a bearer token) |

Without a reachable Ollama the app still starts. Chat then answers "the assistant is temporarily unavailable" and `/health` shows each model with `cooling_until` and `last_error`. Cart, browse and orders keep working.

## 3. Mode B: backend on the Mac, no Ollama change
Needs the built web app in `backend/app/static` (git-ignored). Copy it out of the Docker image once (after Mode A's build):
```bash
cd "/Users/trnasit2501/AI Engineering/twiggy-genie"
docker create --name tg-static twiggy-genie-app
docker cp tg-static:/app/app/static backend/app/static
docker rm tg-static
cd backend
DATABASE_URL=sqlite:///./twiggy.db OLLAMA_BASE_URL=http://localhost:11434/v1 \
MCP_INTERNAL_URL=http://127.0.0.1:8000 uv run uvicorn app.main:app --port 8000
```
Use `docker compose down` first if Mode A is running (same port 8000). Verified on port 8780: `/health` ok, a chat turn answered by `local-qwen3-14b`. Data is in `backend/twiggy.db`; delete it to reset.

## 4. Log in
Open the app and use a **Quick start** profile (ready-made test users), or sign up with email and password. Allergens and diet are changed only on the Profile page.

## 5. Things to try
1. Clear order: "order a spicy veg biryani under Rs 300". Check the cart panel, the preview card, then say "yes" (or click Confirm).
2. Allergen trap: with the shellfish profile, ask "add the prawn curry". It must be refused with a reason and a safe alternative.
3. Multi-turn edit: after adding a dish, say "make it two".
4. Confirmation: say "yes but make it 3". It must not place the order. Only a plain "yes" or the Confirm button does.
5. Browse page: add a dish from restaurant A, then one from restaurant B. A "replace cart?" prompt appears. "No" keeps the cart.
6. Orders page: place an order and watch the status move PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED in about 3 minutes (demo mode). Cancel works until it is out for delivery.

Local 14B models are slow (tens of seconds per turn, more while another job uses Ollama). Wait for the reply.

## 6. MCP Inspector
See [mcp-clients.md](mcp-clients.md): get a token from the "Connect" page or `POST /api/eval/token`, then use the Inspector command there.

## 7. Logs, stop, reset
```bash
docker compose logs -f app      # logs
docker compose down             # stop, keep data
docker compose down -v          # stop and delete the database
```

## 8. Frontend hot reload (optional)
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up web
```
Open http://localhost:5173. Node runs only in the container. Verified: the page returns 200 and `/health` is proxied to the backend. The first start runs `npm install` (about a minute). Stop it with `docker compose -f docker-compose.yml -f docker-compose.dev.yml down`.
