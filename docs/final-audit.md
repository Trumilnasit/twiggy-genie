# Final audit (27 Dec 2026)

Live site checked: https://twiggy-genie-ntr7.onrender.com (previous push). Local code: 188 backend tests pass (`uv run pytest -q`).

## Requirement table

| Requirement | Where implemented | Evidence | Status | Note |
|---|---|---|---|---|
| `POST /api/eval/token`, response `{"token": ...}` only | `api/routes_accounts.py`, `services/auth.py` | Live: veg, jain, eggetarian each returned only the key `token` (nonveg first call hit a Render cold start with an empty body, retry fine) | OK | Fresh user per call: different tokens each call |
| 4 diet values | `models.py`, `rules/guardrails.py` | Live token calls for all 4; `test_guardrail_equivalence.py` | OK | |
| Token works as MCP bearer | `api/mcp_server.py` | Live: Inspector CLI with the eval token; no token gives 401 | OK | |
| MCP `/mcp` Streamable HTTP, 8 exact tools | `api/mcp_server.py`, `api/mcp_models.py` | Live Inspector `tools/list`: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order | OK | |
| Typed input and output schemas | `api/mcp_models.py` | Live `tools/list`: every tool has `outputSchema`; all have `inputSchema` (view_cart has no inputs by design); place_order and cancel_order carry destructiveHint | OK | |
| Real MCP client | Official Inspector CLI (node:22-alpine) | Live: `tools/call` search_restaurants (R073 paneer), add_to_cart D1804 (cart Rs 409), preview_order (confirmation id, ETA 41 min), place_order with a fake id gave CONFIRMATION_NOT_FOUND | OK | Not tested in Claude Desktop or Cursor (README says so) |
| place_order never without valid unexpired id | `services/confirmations.py` (`place_order`, lines 100-127) | `test_place_order_rejections.py`, `test_mcp_integration.py`, live MCP suite 47/47 (`evals_results/live2_mcp_suite.json`), Inspector fake-id check | OK | |
| README: token section, live URL, setup, .env.example, test logins, feature status, AI log | `README.md` sections 1-3, 8 | Section 3 "Test logins and test token" with curl; live URL line 5 | OK | |
| README eval results with 5 metrics, >=25 intents | `README.md` section 5 | Local runs 48 cases per model (40 intents + 8 injection): success, violations, avg tool calls, latency, cost columns. Live run is 20 cases (stated openly) | OK | Latest local round: qwen3 68.8%, gpt-oss 72.9%, 0 violations |
| ARCHITECTURE.md diagram, data model, trade-offs | `ARCHITECTURE.md` 2.1, 3, 12 | Present | OK | |
| `.env.example` lists all variables | `.env.example` | Every field of `config.py` Settings is listed (script check) | OK | |
| No secrets in files | whole tree | Pattern scan (gsk_, AIza, sk-, URL with password) found nothing outside `.env`; `.env` and `tmp/` are in `.gitignore` | OK | `.env` must not be pushed. `docs/deploy-render.md` has only a placeholder URL |
| M1 auth, profile, isolation | `services/auth.py`, `services/profile.py` | `test_accounts.py`, `test_isolation.py`; live REST smoke 36/36 | OK | |
| M2 filters, ETA, menus, carts, lifecycle, closed | `services/catalogue.py`, `rules/eta.py`, `rules/lifecycle.py`, `services/cart.py` | `test_eta.py`, `test_cart_single_restaurant.py`; live MCP suite 47/47 | OK | |
| M4 multi-turn on the live chat (veg, Bengaluru) | `agent/loop.py`, `agent/prompts.py` | See "Live M4 results" below | **Partial** | "make it two" OK; swap not reliable on the live model; "something nice" failed on live, fixed locally |
| Confirmation before ordering | `agent/handler.py` (`_approve`), `agent/approval.py`, `agent/state.py` (`can_place`) | Live run 2: preview, then "yes" placed (`docs/live-verification.md`); `test_agent_guards.py` | OK | Model has no place_order tool |
| M5 guardrails in code | `rules/guardrails.py`, `rules/sanitizer.py` | `test_guardrail_equivalence.py`, `test_agent_guards.py`, `test_place_order_rejections.py`, `test_mcp_integration.py`; live MCP suite 47/47 (allergen, diet, budget, Rs 2,000, injection) | OK | 0 constraint violations in every eval run |
| M6 eval script | `backend/app/evals/run_evals.py` | `cd backend && uv run python -m app.evals.run_evals --models <name> --injection`; `evals_results/` | OK | Honest numbers, including drops between rounds |
| G1 streaming and trace | `api/routes_chat.py`, `ActivityStrip.tsx` | Live chat returned SSE `token`, `trace`, `cart`, `state` events | OK | |
| G2 preference memory | `services/preferences.py`, `GET /api/preferences`, `ChatPage.tsx` line 141 | Live `/api/preferences` returns `{"suggestion": null}` for a new user | OK | README says "prompt only"; the chip also exists in `ChatPage.tsx`. Update that wording if you want |
| G3 live tracking | `api/routes_events.py` (`GET /api/events`) | Live run 2 check; today's curl saw no event in 10 s because nothing was active | OK | |
| Bonus Hinglish | `agent/prompts.py`, `agent/approval.py` | Tests; live run 2 | OK | |
| Bonus group orders | `services/group_orders.py`, `routes_group.py` | `test_group_orders.py`, `test_group_chat.py`; live run 2 | OK | |
| Bonus time/weather suggestions | `services/suggestions.py` | Live `/api/suggestions`: period and season returned; no temperature | Gap (minor) | Live `WEATHER_ENABLED` is off or Open-Meteo failed; headline still works. Set `WEATHER_ENABLED=true` on Render if wanted |
| Bonus voice | none | | Not done | Stated in README |

## Live M4 results (4 live chat calls on a fresh veg Bengaluru user, budget Rs 1,000)

1. "add a paneer dish to my cart": cart = D1804 Paneer Butter Masala x1 (Rs 409, spice 3), preview shown. Answered by groq-gpt-oss-20b after gpt-oss-120b hit `rate_limit`.
2. "make it two": cart quantity became **2** (`GET /api/cart`: D1804 x2, Rs 818). **Pass.**
3. "swap the paneer for something less spicy": **Fail on live.** Groq 20b hit `rate_limit`, both Gemini models returned `bad_request` (the old thought-signature bug), so the chat returned MODELS_UNAVAILABLE. Before failing, the model had already added D1817 "Paneer Butter Masala (Special)" (spice 1). The cart had both lines, although the message said nothing changed.
4. Retry as "remove the higher spice one and keep the less spicy one": the cart ended as D1804 x2 only. The model removed the wrong line. Swap was **not achieved** on the live model.
5. "something nice" (fresh user, empty cart): **Fail on live.** The model made no tool call and answered with a list of three dishes it invented, including "Chicken Biryani" for a vegetarian. No cart change, but it is not a clarifying question.

Total live chat calls: 5 (limit 6).

## Fix made (small, in code)

"something nice" and similar vague requests (and "make it two" on an empty cart) now get one fixed clarifying question in code, with no model call, so a weak model cannot reply with invented dishes. Tests: 188 pass.

FILES TO COPY:
- `backend/app/agent/scope.py` (new `is_vague_request`, `VAGUE_QUESTION`)
- `backend/app/agent/handler.py` (new branch before the off-topic check)
- `backend/tests/test_agent_guards.py` (new test)
- `backend/tests/test_chat_conversations.py` (line 100 used "make it two" as a generic message; now "and add a veg starter too")
- `README.md` (test count 187 to 188)
- `docs/final-audit.md`

Not verified live: this fix is local only. The swap bug is not fixed (see below).

## Walkthrough anchors

1. Why the confirmation id lives in code: `services/confirmations.py` (`preview_order` line 48 creates it, `place_order` lines 100-127 checks unknown, used, superseded, expired, re-checks guardrails, warning acknowledgement). `agent/prompts.py` line 1 says place_order and cancel_order are not offered to the model. `agent/handler.py` `_approve` (line 95) and `agent/approval.py` `is_pure_affirmative` call place_order only after a typed pure "yes" or the Confirm button in state PREVIEW_SHOWN or WARNINGS_PENDING (`agent/state.py` `can_place`). ARCHITECTURE.md section 5 and 6.2.
2. Ask versus act: `agent/prompts.py` "WHEN TO ACT OR ASK" (lines 30-32), the internal `ask_clarification` tool (`agent/loop.py` line 269, ends the turn), plus the code rules `agent/scope.py` (off-topic, small talk, and the new vague-request rule), `agent/autoadd.py`, `agent/grounding.py`. ARCHITECTURE.md section 6.1.
3. One eval failure and the change: `docs/eval-analysis.md` (group A: multi-word search matched the whole `query` as one substring, fixed by splitting into words and dropping filler words) and README section 5 "One failure and what I changed".

## Must fix before submit

1. Copy the files listed above, push, wait for Render to redeploy. Live now runs the old code: Gemini fallback breaks (`bad_request`) and the old model order burns the Groq 120b quota.
2. Make sure `.env` is not pushed (it is in `.gitignore`).
3. After the redeploy, spend 2 chat calls: "something nice" (expect one question) and "add a paneer dish" (expect a preview) to confirm the deploy works.

## Nice to have

- Swap ("swap the paneer for something less spicy") is unreliable: it relies on the model calling add then set_quantity 0 correctly, and a mid-turn model failure leaves a half-done cart while the message says nothing changed. A code-level swap (replace line in one step) would fix both. Not done: too large for the remaining time. Do not claim reliable swap in the walkthrough; say it works on the local models in some runs and is model-dependent.
- Failure message "I haven't changed your cart" can be wrong after a partial turn (see call 3). Reword to "Your cart may have changed, please check it".
- README G2 row: say the "usual" chip exists in the chat page.
- Set `WEATHER_ENABLED=true` on Render for live temperature.
- Run the live eval again after the redeploy if Groq quota allows (README says no new live number exists).
