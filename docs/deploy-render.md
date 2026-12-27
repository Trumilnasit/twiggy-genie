# Deploy: Render (app) + Neon (Postgres) + UptimeRobot (keep-alive)

Why this split: Render's free Postgres expires after 30 days, but the live link must stay up until 31 Jan, so the database is on Neon. Render's free web service sleeps after 15 minutes without traffic and needs about 1 minute to wake, so UptimeRobot calls `/health` every 5 minutes.

Run all commands on the personal Windows machine (PowerShell). Nothing here is done from the company laptop.

## A. Move the project to the Windows machine

Copy the `twiggy-genie` folder (USB, cloud drive or zip). Leave out: `.venv`, `node_modules`, `dist`, `backend/app/static`, `tmp`, `.env`, `*.db`, `__pycache__`, `.pytest_cache`, `.hypothesis`, `evals_results` is fine to keep (it holds the eval numbers).

Zip approach on the Mac: zip the folder with the same exclusions, then unzip on Windows.

```sh
zip -r twiggy-genie.zip twiggy-genie -x "*/.venv/*" "*/node_modules/*" "*/dist/*" "*/backend/app/static/*" "*/tmp/*" "*/.env" "*.db" "*/__pycache__/*" "*/.pytest_cache/*" "*/.hypothesis/*"
```

Robocopy approach (source folder already on Windows, for example a copied drive):

```powershell
robocopy D:\twiggy-genie C:\work\twiggy-genie /E /XD .venv node_modules dist static tmp __pycache__ .pytest_cache .hypothesis .git /XF .env *.db
```

`static` is excluded only inside `backend\app`; if you have another folder with that name, re-check after copying that `frontend` and `backend\app` are complete.

## B. Secret scan

```powershell
cd C:\work\twiggy-genie
docker run --rm -v "${PWD}:/repo" zricethezav/gitleaks:latest detect --source /repo --no-git -v
```

It must report `no leaks found`. Also confirm `.env` does not exist in the folder.

## C. Create the public GitHub repo and push

Create an empty public repository on github.com (no README, no .gitignore). Then:

```powershell
cd C:\work\twiggy-genie
git init
git add .
git status          # check .env, tmp, .venv are NOT listed
git commit -m "Twiggy Genie"
git branch -M main
git remote add origin https://github.com/<you>/twiggy-genie.git
git push -u origin main
```

The brief asks for commits spread across the five days. One commit does not show that. If you have the time, make several smaller commits (for example one per folder: `git add backend` then commit, and so on) instead of a single one.

## D. Create the LLM keys

- Groq: console.groq.com, API Keys, Create API Key.
- Gemini: aistudio.google.com, Get API key. Open the model list and confirm `gemini-2.5-flash` is available on the free tier. If not, edit `model:` in `models.hosted.yaml` and push again.

Never commit keys. They go only into the Render dashboard.

Free-tier limits (check each console, they change): Groq's free tier for gpt-oss allows roughly 30 requests per minute, with limits on requests and tokens per day. Gemini's free tier has its own per-minute and per-day caps. The chain tries Groq 120b, then Groq 20b, then Gemini automatically on 429 or 5xx. If all three are exhausted, chat shows a short "temporarily unavailable" message and nothing is changed. Hidden tests that call `/mcp` directly do not use an LLM, so they are not affected.

## E. Neon database

1. neon.com, create a project. Pick the AWS Singapore region (same area as Render's Singapore region in `render.yaml`).
2. Open Connect, copy the connection string. It looks like `postgresql://user:pass@ep-xxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`. Use it as is. The app rewrites it to the psycopg driver form itself and keeps `sslmode=require`.
3. Neon scales to zero after 5 minutes without queries. The first query after that takes a few hundred milliseconds. The uptime monitor hits `/health`, which runs `SELECT 1`, so the database also stays warm.

## F. Render

1. dashboard.render.com, New, Blueprint, connect the GitHub repo. Render reads `render.yaml` (Docker, free plan, health check `/health`, Singapore).
   Alternative: New, Web Service, Docker, free plan, health check path `/health`, and add the same env vars by hand.
2. Fill the env vars marked as not synced:
   - `DATABASE_URL`: the Neon string.
   - `GROQ_API_KEY`, `GEMINI_API_KEY`.
   - `APP_BASE_URL`: `https://<your-service>.onrender.com` (visible after the service is created; set it, then redeploy).
3. Deploy. The first build takes several minutes (Node build stage plus Python install). The first start seeds 120 restaurants and 3,000 dishes into Neon once, in a single transaction. Later starts skip seeding.
4. Wait until `https://<app>.onrender.com/health` returns `"status":"ok"` and `"database":"ok"`. The three models show `available: true` when their keys are set.

Render sets `PORT` and the container listens on it. The app reaches its own `/mcp` at `http://127.0.0.1:$PORT` automatically.

## G. UptimeRobot

uptimerobot.com, free account, Add New Monitor: type HTTP(s), URL `https://<app>.onrender.com/health`, interval 5 minutes. This keeps the instance awake and Neon warm.

Note: Render's free tier has a monthly instance-hour allowance (about 750 hours). One always-on service fits in a month, but do not run a second free web service in the same account.

## H. Smoke tests (PowerShell)

```powershell
$u = "https://<app>.onrender.com"
curl.exe -s "$u/health"

$t = (Invoke-RestMethod -Method Post "$u/api/eval/token" -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}').token
$t

curl.exe -s -o NUL -w "%{http_code}`n" -X POST "$u/mcp" -H "Content-Type: application/json" -d "{}"   # expect 401

curl.exe -N -s -X POST "$u/api/chat" -H "Authorization: Bearer $t" -H "Content-Type: application/json" `
  -d '{\"message\":\"order something spicy under 300, no peanuts\"}'
```

MCP Inspector (needs Node on the personal machine, or run it in Docker):

```powershell
npx @modelcontextprotocol/inspector
```

Choose transport Streamable HTTP, URL `https://<app>.onrender.com/mcp`, add header `Authorization: Bearer <token>`, connect, and list tools (8 expected). See `docs/mcp-clients.md` for Claude Desktop and Cursor.

Also open the site in an incognito window, sign up, and run through chat, cart, preview, confirm, and tracking once.

## I. Submission form

- Repo URL: `https://github.com/<you>/twiggy-genie`
- Live URL: `https://<app>.onrender.com`
- 3-line description (under 600 characters), draft:

```
Twiggy Genie is a food-ordering assistant: a commerce API, a remote MCP server (8 tools, bearer auth) and a streaming chat app that orders through the same tools.
Built with FastAPI, Postgres, the official MCP SDK, a config-driven LLM router with automatic failover, and React. Allergen, diet, budget and confirmation rules are enforced in code, and injected restaurant text never reaches the model.
Next: voice ordering, saved addresses, and more eval cases per model.
```

Update the last line to match what you actually ship, and check the character count.

## J. Troubleshooting

- Slow first request (about 1 minute): the instance was asleep. The UptimeRobot monitor prevents this; check that it is active.
- Deploy fails at start with a database error: check `DATABASE_URL` for stray spaces or quotes. Neon strings need `sslmode=require`.
- Chat says "temporarily unavailable": open `/health`. If models show `available: false`, the key is missing or empty. If `cooling_until` is set, that provider returned 429 and the chain is using the next one. Wait for the cooldown or check the quota in the Groq or AI Studio console.
- Gemini returns 400 or 404: the model id is not available on your key. Pick one from the AI Studio list and edit `models.hosted.yaml`.
- Groq 429 under load: expected on the free tier, failover to Gemini is automatic.
- First query slow after idle: Neon waking from scale to zero. The pool pre-ping reconnects without errors.
- Logs: Render dashboard, your service, Logs. Look for `Startup stopped` (seed or database problem) or provider errors.
- Seed data is only loaded into an empty database. To reseed, drop the tables in the Neon SQL editor and redeploy.
