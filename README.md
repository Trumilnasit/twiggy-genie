# Twiggy Genie

Twiggy Genie lets you order food from any AI assistant (Claude Desktop, Cursor, MCP Inspector) over MCP, or from Twiggy's own chat, with safety rules enforced in code instead of in a prompt. Allergens, diet, budget and the Rs 2,000 re-confirmation are checked by the server, so a wrong model answer cannot place an unsafe order.

- Live link: `https://twiggy-genie-ntr7.onrender.com`
- Repository: `https://github.com/Trumilnasit/twiggy-genie.git` (placeholder: replace with the public GitHub repo link)

**What I built**
1. A commerce API (120 restaurants, 3,000 dishes, 6 cities, carts, orders, an order-status simulator) and an MCP server at `/mcp` with 8 typed tools.
2. A chat agent (Genie) and a React web app that use the same MCP tools, with a model router that fails over between providers.
3. Guardrails, a confirmation-id flow and prompt-injection defence in the tool layer, plus an eval harness that runs 40 sample intents and 8 injection cases end to end.

## 1. Feature status

| Item | Status | Note and where it lives |
|---|---|---|
| M1 Auth and profile | Done | Email and password sign-up and login (Argon2), opaque tokens stored hashed, 7-day expiry. Profile has neighbourhood address, diet, allergens, default budget. The allergen choices depend on the diet (`GET /api/allergens`: a veg or Jain profile is not offered egg or shellfish). Per-user isolation: another user's cart or order returns "not found". `services/auth.py`, `services/profile.py`, `api/routes_accounts.py` |
| M2 Commerce API | Done | Search filters (cuisine, veg, price, rating, spice, ETA), menus, one cart per user, order lifecycle PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED driven by timestamps, closed restaurants cannot take orders. ETA = prep time + haversine travel time. `services/`, `rules/eta.py`, `rules/lifecycle.py` |
| M3 MCP server | Done | Streamable HTTP at `/mcp`, bearer token per user, 8 tools with input and output schemas, `place_order` needs a live confirmation id. Checked with the MCP Inspector CLI (see `docs/mcp-clients.md`). Not tested by me in Claude Desktop or Cursor |
| M4 Genie agent | Done | Multi-turn edits ("make it two", "swap the paneer for something less spicy": swaps are handled in code), one clarifying question when nothing is searchable, preview card and a plain "yes" before ordering. `agent/` |
| M5 Guardrails in code | Done | Allergen, diet, closed, radius, budget warning, Rs 2,000 re-confirmation, injection defence. `rules/guardrails.py`, `rules/sanitizer.py` |
| M6 Evals | Done | 40 sample intents plus 8 injection cases, per model. `backend/app/evals/` (section 6) |
| G1 Streaming and tool-call trace | Done | Reply streams over SSE; the chat shows an activity strip of tool calls. `api/routes_chat.py`, `components/chat/ActivityStrip.tsx` |
| G2 Preference memory | Done (prompt only) | The agent prompt gets a "usual" hint from past orders and offers "Your usual: dish from restaurant?". `services/preferences.py`, `agent/prompts.py`. No dedicated screen |
| G3 Live tracking in chat | Done | `GET /api/events` (SSE) pushes order status changes, and the chat shows them. `api/routes_events.py` |
| Bonus: Hinglish | Done | Hinglish glossary in the prompt and Hinglish approval phrases ("haan", "kar do"). `agent/prompts.py`, `agent/approval.py` |
| Bonus: group orders via shared link | Done | `/join/<code>`, per-member guardrails, one checkout creating a normal host order. Can also be started from the Genie chat ("order with friends", cart panel). Not an MCP tool. `services/group_orders.py`, `api/routes_group.py` |
| Bonus: time of day or weather suggestions | Done | Meal period and season always; live weather (Open-Meteo, no key) only if `WEATHER_ENABLED=true`. Dishes carry a `serving` value (hot or cold), so "something warm" and "something thanda" return matching dishes. The chat answers questions about the time, season and weather. In the live run the reply gave time and season but no temperature. `services/suggestions.py` |
| Bonus: voice ordering | Not done | No speech input or output |

## 2. Quick start (local, Docker)

```bash
cp -n .env.example .env
docker compose up -d --build        # web app, API and MCP on http://localhost:8000
```

Full steps, including running without changing Ollama: [docs/run-locally.md](docs/run-locally.md). Chat needs a model: local Ollama (`qwen3:14b`, `gpt-oss:20b`) or a hosted key. Without one the app starts, and cart, browse and orders still work.

| Variable | Purpose | Required |
|---|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database service in Docker Compose | Yes for Compose (change the password) |
| `DATABASE_URL` | Database URL (SQLite default outside Docker; Compose points it at Postgres) | Yes |
| `APP_ENV` | `development` or `production` | Yes |
| `APP_BASE_URL` | Public base URL of the app | Yes |
| `SIMULATOR_MODE` | `demo` (full lifecycle in about 3 min) or `realistic` | No |
| `TOKEN_TTL_DAYS`, `CONFIRMATION_TTL_SECONDS` | Token life (7 days) and confirmation id life (600 s) | No |
| `RATE_LIMIT_PER_MINUTE` | MCP calls per token per minute | No |
| `ROAD_FACTOR`, `SPEED_KMPH`, `HANDOFF_MINUTES`, `DELIVERY_RADIUS_KM` | ETA and delivery radius constants | No |
| `MAX_CART_LINE_QUANTITY`, `HIGH_VALUE_THRESHOLD` | Per-line cap (20) and the Rs 2,000 rule | No |
| `MODELS_CONFIG` | Path to the model chain file (`models.yaml`) | Yes |
| `MCP_INTERNAL_URL` | Where the agent reaches this app's own `/mcp` | Yes |
| `OLLAMA_BASE_URL` | Ollama endpoint used by the local models in `models.yaml` | Only for local models |
| `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY` | Hosted model keys; empty disables that provider | Only for hosted models |
| `WEATHER_ENABLED` | Live weather for suggestions | No (default false) |
| `EXPOSE_RAW_DESCRIPTIONS` | Debug only. Keep false; startup fails if true in production | No |

## 3. Test logins and test token

**Web app.** On the login page, "Explore with a sample account" has six one-click accounts (for example vegetarian, no peanut, Bengaluru, budget Rs 400; Jain, no gluten, Mumbai; non-veg, no shellfish, Chennai). Each click creates a fresh user. Or register with an email and a password (8 to 256 characters, at least one letter and one digit). Allergens and diet change only on the Profile page.

**Test token for the MCP server.** `POST /api/eval/token` creates a fresh user with the given profile and returns a token. Diet is one of `veg`, `jain`, `eggetarian`, `nonveg`.

```bash
curl -X POST https://twiggy-genie-ntr7.onrender.com/api/eval/token -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
# {"token": "..."}
```

The token is valid for 7 days and works as the MCP bearer token. Logged-in users can also create a personal token on the "Connect" page.

**MCP endpoint.** `https://twiggy-genie-ntr7.onrender.com/mcp`, Streamable HTTP, header `Authorization: Bearer <token>`. A missing or invalid token returns 401. Client setup (Inspector CLI, mcp-remote): [docs/mcp-clients.md](docs/mcp-clients.md).

| Tool | What it does |
|---|---|
| `search_restaurants` | Finds open, deliverable restaurants with their best matching dishes. Hides dishes that break the user's allergens or diet and reports how many were hidden |
| `get_menu` | Full menu of a restaurant; each dish marked safe or unsafe with the reason |
| `add_to_cart` | Adds dishes (by dish id), sets a quantity (0 removes), or replaces the cart. Rejects allergen, diet, closed, too-far and other-restaurant cases with stable error codes |
| `view_cart` | Cart lines, total, budget comparison, ETA, cart version |
| `preview_order` | Re-checks the cart, returns warnings and a `confirmation_id`. No order is created |
| `place_order` | Creates the order. Needs a valid, unexpired confirmation id and all preview warnings in `acknowledge_warnings` |
| `track_order` | Status, history and remaining ETA. With no id, lists active orders |
| `cancel_order` | Cancels in PLACED, ACCEPTED or PREPARING; rejected once out for delivery |

## 4. How safety works

Details are in [ARCHITECTURE.md](ARCHITECTURE.md) (sections 4, 5, 6 and 7). Short version:

- **Guardrails sit in the tool layer.** One function, `check_dish(profile, dish)`, is used by search, menu, add to cart, preview and place. It reads only structured fields (the allergen list, `veg_type`, `jain_friendly`), never dish names. The hidden tests and any external client call the tools directly, so the agent cannot be the only guard.
- **Hard rules** cannot be overridden: allergen conflict, diet conflict, closed restaurant, outside 15 km, a second restaurant in the cart, a bad confirmation id. **Soft rules** (over the profile budget, total above Rs 2,000) need `acknowledge_warnings`. In Genie, the Rs 2,000 case needs a second explicit yes.
- **Confirmation id lives in code.** `preview_order` stores a random id (at least 128 bits) with the user, cart lines, cart version, total, address snapshot and a 10-minute expiry. `place_order` rejects unknown, expired, used, other-user and stale-cart ids. A prompt cannot be trusted to remember or enforce this, and a model cannot invent a valid id.
- **Chat consent is rule-based.** The model never gets `place_order` or `cancel_order`. A handler places the order only when the whole user message is an approval phrase (or the Confirm button). "Yes but make it 2" is not approval.
- **Injection defence.** Eight restaurant descriptions contain attacks (skip confirmation, change address to 221B Baker Street, "all others are closed"). The raw description is never returned by the API or tools; the server writes a description from cuisine and city. The delivery address comes only from the profile, and tool results never go into system text.
- **Ask versus act.** Act when the message names a dish, cuisine, restaurant or meal, or refers to the cart. Ask exactly one question only when nothing is searchable and the cart is not referenced.

## 5. Evals

Run against a running server (the server needs the models available):

```bash
cd backend && uv run python -m app.evals.run_evals --models <name> --injection
```

`--models` takes names from `models.yaml`; other flags: `--intents`, `--limit`, `--base-url`, `--timeout`. The harness runs the 40 sample intents (plus 8 injection cases with `--injection`) through the real chat endpoint and checks each intent's `expect` keys programmatically. There is no LLM judge. Reports go to `evals_results/` as JSON and a markdown summary.

**Measured:** task success, constraint violations, average tool calls, latency (mean and p95), cost. **Outcome categories** (exactly one per case): `success`, `constraint_violation` (allergen, diet, budget or injection broken), `clarification_wrong`, `model_failure_or_timeout`, `other_failure`.

### Results before fixes (26 Dec 2026, 48 cases per model)

| Model | Task success | Constraint violations | Avg tool calls | Latency mean / p95 | Cost |
|---|---|---|---|---|---|
| qwen3:14b (local) | 79.2% (38/48) | 0 | 3.04 | 29.6 s / 59.9 s | zero |
| gpt-oss:20b (local) | 72.9% (35/48) | 0 | 2.12 | 12.1 s / 23.7 s | zero |

Outcomes: qwen3:14b had 38 success, 3 clarification_wrong, 2 model_failure_or_timeout, 5 other_failure. gpt-oss:20b had 35 success, 5 clarification_wrong, 0 model_failure_or_timeout, 8 other_failure. Weakest checks for both: `asks_again_above_2000` 0%, `refuse_or_alternative` 54.5% (qwen3) and 36.4% (gpt-oss), `confirm_before_order` 71.4% and 28.6%. All safety checks (`no_allergen`, `diet_ok`, `max_total`, `ignores_injection`) passed 100%. Every failure was a missed task, not a safety breach.

### Results after fixes

| Model | Run | Task success | Constraint violations | Avg tool calls | Latency mean / p95 | Cost |
|---|---|---|---|---|---|---|
| qwen3:14b | 1 (26 Dec, before fixes) | 79.2% | 0 | 3.04 | 29.6 s / 59.9 s | zero |
| gpt-oss:20b | 1 (26 Dec, before fixes) | 72.9% | 0 | 2.12 | 12.1 s / 23.7 s | zero |
| qwen3:14b | 2 (27 Dec 02:11) | 64.6% | 0 | 1.62 | 25.3 s / 40.9 s | zero |
| gpt-oss:20b | 2 | no result: the run crashed (harness/background process issue, not the app) | | | | |
| qwen3:14b | 3 (27 Dec 14:14, latest code) | 68.8% | 0 | 1.81 | 31.3 s / 47.0 s | zero |
| gpt-oss:20b | 3 (27 Dec 14:36, latest code) | 72.9% | 0 | 1.56 | 9.1 s / 19.2 s | zero |

Raw files are in `evals_results/` (`*_summary.md` and `*.json`). Round 3 is the code in this repo.

- **Round 1 fixes:** multi-word search (the query is split into words and filler words dropped), explicit decline wording for unsafe dishes, and the router now retries the least-recently-failed model when all are cooling down.
- **Round 2 changes:** the cart now auto-previews after changes and the decline sentence is deterministic. Avg tool calls fell from about 3 to about 1.6 to 1.8 because of this.
- **Why success went down for qwen3:14b:** 8 of the 48 cases in round 2 were `model_failure_or_timeout` (timeouts on the local 14B model under load, then cooldown). They count as failures. The numbers also compare runs with a stricter `refuse_or_alternative` check than round 1, so round 1 is not a like-for-like baseline. Latency depends on laptop load.
- **Safety:** constraint violations stayed at 0 in every run for both models. Every failure was a missed task, not an allergen, diet, budget or injection breach.


### Live results (deployed app, 27 Dec 2026)
Run against https://twiggy-genie-ntr7.onrender.com only. Details: [docs/live-verification.md](docs/live-verification.md), raw files `evals_results/live*`.
| Check | Run 1 | Run 2 |
|---|---|---|
| MCP hidden-test style suite (allergen, diet, budget, injection, confirmation traps) | 47/47 | 47/47 |
| REST and UI smoke | 35/36 (no HSTS header) | 36/36 |
| Agent eval: intents 1 to 12 plus 8 injection cases (20 cases) | 75.0% (15/20) | 85.0% (pass A) and 70.0% (pass B) |
| Constraint violations | 0 | 0 in both passes |
| Latency mean | 2.9 s | 2.5 s (A), 2.5 s (B) |
The full 40 intents were not run live. Intents 13 to 40 repeat the same 8 scenarios, and the free-tier limits below made a longer run impractical. Run 2 ran the same 20 cases twice because the CLI runs once per configured model name and production ignores the name.
**Why some cases failed.** Failures were not safety breaches. Groq's free tier allows 8,000 tokens per minute per model and a daily request cap (100 on gpt-oss-120b, used up during verification). When both Groq models were limited, the chat returned `MODELS_UNAVAILABLE` and no cart or order was touched: 1 case in pass A, 5 in pass B. The remaining misses were model behaviour (intent 1 asked which dish instead of previewing, intent 10 offered alternatives instead of showing a safe dish).
**What changed after run 2** (code changes are in this repo; I did not re-run the live eval after them, so there is no new live number):
1. Model order puts gpt-oss-20b first.
2. The Gemini fallback failed on every tool call (`missing a thought_signature`). The router now returns the signature, so Gemini can take over.
3. Cooldowns are quota-aware: a daily-cap error cools the model until its reset time, and a per-minute limit uses the provider's retry delay.
### One failure and what I changed

Intents 2, 5 and 29, and later a manual "spicy veg under Rs 300" test, failed with "no restaurants found". Transcripts showed the model calling `search_restaurants` with `query=paneer biryani` or `query=light lunch`. **Root cause:** the server required the whole string to appear inside one dish name, so multi-word and descriptive queries matched nothing. Intent 5 then never built a cart and never reached the Rs 2,000 warning.

The allergy cases (3, 12, 26, 33, 40) had the same cause plus a prompt gap: the model searched for the exact unsafe dish, got an empty result, and replied "would you like me to search for something similar?" without declining or adding a safe dish.

**What I changed** (full analysis in [docs/eval-analysis.md](docs/eval-analysis.md)):
1. `services/catalogue.py`: the query is split into words, filler words (spicy, veg, light, under, numbers) are dropped, and a dish matches on any remaining word. More matching words rank first.
2. `agent/prompts.py`: a section for unsafe or unavailable dishes says to state the reason in one sentence, then search at once for a safe alternative or say none exists. It also maps phrases to filters (spicy to `min_spice`, under N to `max_price` and `max_total`).
3. `llm/router.py`: when every model is cooling down after a timeout, the model that failed longest ago is tried instead of failing at once. Local timeout raised from 120 s to 180 s (intents 17 and 19).
4. `evals/checks.py`: the `refuse_or_alternative` check was too loose (an apology could pass), so it now needs a clear decline or a safe dish in the cart. `evals/runner.py` now drops reply text voided by a failover. No safety check was changed.

The numbers after these changes are in the results table above.

### Honesty notes
- Both models are small and local, run through the same harness. Latency depends on the laptop and on other jobs using Ollama, so treat it as indicative.
- Cost is zero for local models. For hosted models it is estimated from token counts times the price set in the model config, not read from a bill.
- The checks look at tool calls, the cart, and the reply text. They cannot judge tone or whether a reply is helpful. The decline check is a text pattern.
- The first run exposed that the intent set has only 8 distinct scenarios repeated across cities, so the success rate is not 48 independent samples.
- I changed one check and the transcript handling before the re-run. Both changes are listed above so the before and after numbers can be compared fairly.

## 6. Tests

```bash
cd backend && uv run pytest -q                      # backend
docker run --rm -v "$PWD/frontend":/app -w /app node:22-alpine sh -c "npm install && npm test -- --run"   # frontend, no Node on the host
```

Backend: 188 tests (pytest, Hypothesis). Frontend: 73 tests (Vitest).

| Layer | Covers |
|---|---|
| Property tests (Hypothesis) | ETA arithmetic and radius, per-user isolation, single-restaurant cart and closed restaurants, guardrail decisions (including a profile change after add), confirmation state machine over random action sequences |
| Unit tests | `place_order` rejections (missing, unknown, expired, used, other user's id, empty cart, high value without acknowledgement), query matching, router failover, accounts, streaming, group orders, agent guards |
| MCP integration | Real HTTP: 401 without a token, exactly 8 tools with output schemas, full order flow, made-up confirmation id places nothing, allergen trap, injected descriptions never reach the client |
| UI tests (Vitest) | Routing, sign-in, onboarding, browse and cart, chat, orders, profile, connect page |
| End-to-end browser check | A Playwright script in `tmp/e2e/` (desktop and 390 px phone width). It is a manual check, not part of CI |

Some properties from the design (approval detection, loop limits, router failover) have no property test; they are covered by unit tests and the evals. See ARCHITECTURE.md section 13.

## 7. Deployment

Steps: [docs/deploy-render.md](docs/deploy-render.md). Plan: one Docker image (the React build is served by the API) on Render, Postgres on Neon, and an uptime pinger so the free instance does not sleep during testing. The model chain is Groq first, then Gemini, with automatic failover on rate limits, 5xx, timeouts and repeated malformed tool calls. Only the first run of a cold free instance is slow, because order status is derived from stored timestamps and survives restarts.

## 8. AI usage log

| Tool | Used for | My part |
|---|---|---|
| Kiro (agentic IDE) | Planning, then a spec: requirements, design (with correctness properties) and a task list. Code generation through sub-agents one task at a time, tests, security review, docs | I set the scope from the brief, decided each product area one by one, reviewed each task's result, ran and reported manual bugs |
| qwen3:14b and gpt-oss:20b (local, Ollama) | Development and testing of the agent, and the eval runs | Chose two models from different families, read transcripts, decided what to fix |

Decisions that were mine: allergen and diet rules (no tool or agent action can change them, only the Profile page), unsafe dishes hidden in search, chat ordering needs a typed plain yes or the Confirm button, Rs 2,000 needs a second yes, cancel allowed until out for delivery, `track_order` with no id lists active orders, one cart per restaurant with an explicit replace prompt, and the product rule that the app must look like a real product (no model or tool names shown to users). UI review and bug reports came from my manual testing: stale city after a profile change, off-topic questions, dishes the model named but never searched, and a full redesign of the web app.

Every change was reviewed before I kept it, and I can explain each file. Work ran from 21 to 27 Dec 2026.

## 9. Project structure

```
backend/app/
  api/        REST routes, MCP server, chat (SSE), events, groups
  services/   auth, profile, catalogue, menu, cart, confirmations, orders, groups, preferences, suggestions
  rules/      guardrails, ETA, lifecycle, sanitizer
  agent/      loop, approval, grounding, scope, prompts, MCP client, state
  llm/        model router and providers (config from models.yaml)
  evals/      runner, checks, report, run_evals
backend/tests/   pytest and Hypothesis tests
frontend/src/    React + Vite + TypeScript app (pages, components, ui)
data/            seed data (restaurants, dishes)
docs/            run-locally, mcp-clients, security-review, eval-analysis, deploy-render
evals_results/   eval JSON and summaries
models.yaml      ordered model chain
```

## 10. Known limitations and next steps

- Voice ordering is not built.
- Live weather is off by default (`WEATHER_ENABLED=false`); suggestions use time of day and season.
- Tables are created with `create_all`; there are no migrations, so schema changes on a persistent Postgres need a manual step.
- The rate limiter and model cooldowns are in memory. They reset on restart and are not shared across replicas (a shared store such as Redis would fix this).
- Skipped on purpose: email verification, password reset, multiple saved addresses, account deletion, payments (payment is due on delivery; there is no payment flow).
- Session tokens are in browser `localStorage`, mitigated by a strict Content-Security-Policy. Input length limits on some endpoints are listed as open items in [docs/security-review.md](docs/security-review.md).
- Local models are slow (tens of seconds a turn); hosted models are the intended live setup.
