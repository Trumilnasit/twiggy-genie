# Security review

Scope: task 18.2 (requirements 17.1 to 17.6, 19.5, 10.12). No git history exists yet, so history scanning is a pre-push step (see the checklist).

## Checked

| Area | Result |
|------|--------|
| Secret scan of repository files (key patterns `sk-`, `gsk_`, `AIza`, `AKIA`, `Bearer ey`, private keys, `password/secret/api_key = "..."`; excluding `.venv`, `node_modules`, `dist`, `tmp/`, `data/`, lockfiles, `.env`) | No findings |
| `.env` ignored | Listed in `.gitignore` (also `tmp/`, `.venv/`, `node_modules/`, `dist/`) |
| `.env.example` completeness | Compared programmatically with every field of `Settings`: all present after adding `MCP_INTERNAL_URL`. It also lists `OLLAMA_BASE_URL` (read by `models.yaml`), `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY` and the Postgres variables. Keys are empty. `POSTGRES_PASSWORD=change-me` is a placeholder |
| `models.yaml`, compose files, Dockerfile, README | Only env var names, no key or password values |
| `EXPOSE_RAW_DESCRIPTIONS` | Defaults to false in `config.py`, false in `.env.example`, forced to `"false"` in `docker-compose.yml` |
| Production guard | `Settings` now refuses to load when `APP_ENV=production` and `EXPOSE_RAW_DESCRIPTIONS=true` (verified by hand) |
| `X-Eval-Model` | `routes_chat.py` ignores the header when `APP_ENV=production` |
| Rate limits | Signup and login: 20/min per client IP. Eval token: 60/min per IP. MCP tool calls: `RATE_LIMIT_PER_MINUTE` per hashed token (the raw token is never a limiter key) |
| Docker | Backend image now runs as a non-root `app` user. No secrets in the image. `backend/.dockerignore` excludes `.env`, `.env.*`, tests and local DBs (the compose build context is `./backend`, so the root `.env` is never sent to the build anyway) |

## Changed

- `backend/app/config.py`: startup validator for the production and raw-description combination.
- `backend/app/main.py`: middleware adding `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and a Content-Security-Policy (`default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'`). It only adds response headers, so SSE and `/mcp` streams are unaffected. No CORS middleware is installed, so cross-origin browser calls are blocked and no credentials are shared (the app is same-origin).
- `.env.example`: added `MCP_INTERNAL_URL`, `OLLAMA_BASE_URL`, comment on the debug flag.
- `docker-compose.yml`: `EXPOSE_RAW_DESCRIPTIONS` pinned to false; `models.yaml` mounted read-only at `/models.yaml` (inside the image a relative `MODELS_CONFIG` resolves against `/`, so without the mount the model chain would be empty).
- `backend/Dockerfile`: non-root user. `backend/.dockerignore`: `.env*`.

## Gaps that need edits outside this task's files

1. `routes_accounts.py`: `Credentials.email` and `password` have no `max_length`. Argon2 hashing of a very large password is a CPU and memory cost for an unauthenticated endpoint. Suggested: `Field(max_length=254)` for email, `Field(max_length=256)` for password. Also bound `ProfileBody.allergens` / `EvalTokenBody.allergens` (`max_length` about 20), `city`, `neighbourhood`, `diet` (about 64) and `budget` / `default_budget` (`ge=0, le=1_000_000`).
2. `routes_commerce.py`: `PlaceBody.acknowledge_warnings` is an unbounded list, and `CartItem.quantity` has no bounds (the service layer enforces 1 to 20). Suggest `max_length` on the list.
3. `mcp_models.py`: no size limits on string and list fields (the service layer validates content). The `add_to_cart` items list should have a `max_length`.
4. Rate limiting by `request.client.host`: behind a reverse proxy every user shares the proxy IP, so signup and login would share one 20/min bucket. If hosted behind a proxy, run uvicorn with `--proxy-headers --forwarded-allow-ips` set to the proxy, or key on the forwarded address.
5. `/health` returns `app_env` and `expose_raw_descriptions` without authentication. Low risk, but remove if you prefer not to disclose them.
6. The backend `Dockerfile` has no Node build stage, and `main.py` does not serve the built frontend. The design (Deployment) expects one image serving the web app, so this is task 18.1 territory. The CSP above is written for that same-origin setup.

## Known trade-offs

- Session token is kept in browser `localStorage`: any XSS could read it. Mitigated by the CSP (`script-src 'self'`), no `dangerouslySetInnerHTML`-style rendering of model or restaurant text, and 7-day token expiry. Cookies with `HttpOnly` would need CSRF handling and do not suit bearer-token MCP clients.
- Rate limiter and LLM cooldowns are in memory: they reset on restart and are per process. Fine for one instance, not for several replicas.
- Tables are created with `create_all` and there are no migrations, except `ensure_schema()`, which adds the new `users` columns. Schema changes on a persistent Postgres need manual handling or a reset.
- Opaque tokens are stored hashed; passwords are Argon2 hashed. Password policy: 8 to 256 characters with at least one letter and one digit, checked in the service (`auth.validate_password`), and sign-up requires a matching `confirm_password`. No email verification or password reset (documented scope decision).
- The CSP allows `'unsafe-inline'` styles because of Tailwind and inline style attributes. Scripts stay `'self'`.

## Pre-push checklist

1. Confirm `.env` is not tracked: after `git init`, run `git status --short` and check `.env` does not appear (it is ignored), and `git ls-files | grep -E '(^|/)\.env$'` prints nothing.
2. Scan the new repository, including history, before the first push:

   ```bash
   docker run --rm -v "$PWD:/repo" zricethezav/gitleaks:latest detect --source /repo --verbose --redact
   ```

   (Newer gitleaks versions also accept `gitleaks git /repo`. Run it again after the last commit, since history is what gets published.)
3. If any key was ever typed into a tracked file, rotate it. Removing it in a later commit does not remove it from history.
4. Check `docker compose config` output for the live deployment shows `APP_ENV=production` and `EXPOSE_RAW_DESCRIPTIONS=false`.
5. Replace `POSTGRES_PASSWORD=change-me` in the deployed `.env` with a strong value.
6. Put real LLM keys only in the host's `.env` or secret store.
