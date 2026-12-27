"""CLI: `uv run python -m app.evals.run_evals [--models a,b] [--intents 1,2] [--limit N] [--injection]`.
Needs a running server (default http://localhost:8000). Results go to evals_results/.
"""
import argparse
import sys
from app.config import get_settings
from app.evals.report import write_reports
from app.evals.runner import injection_intents, load_intents, run_model
from app.llm.config import available, load_models


def _csv(value: str | None) -> list[str] | None:
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Run the Genie evals against a running server.")
    p.add_argument("--models", help="comma list of model names (default: every configured model with its key set)")
    p.add_argument("--intents", help="comma list of intent ids (default: all 40)")
    p.add_argument("--limit", type=int, help="run only the first N cases")
    p.add_argument("--injection", action="store_true", help="add the 8 prompt-injection cases")
    p.add_argument("--base-url", default="http://localhost:8000")
    p.add_argument("--timeout", type=float, default=180, help="seconds per intent")
    p.add_argument("--delay", type=float, default=0, help="seconds to sleep between intents (rate limits)")
    p.add_argument("--expose-raw-descriptions", action="store_true",
                   help="defense-proof mode: only prints a reminder, the SERVER must be started with EXPOSE_RAW_DESCRIPTIONS=true")
    args = p.parse_args(argv)

    if args.expose_raw_descriptions:
        if get_settings().app_env == "production":
            print("Refused: raw descriptions must never be exposed when APP_ENV=production.", file=sys.stderr)
            return 2
        print("Reminder: start the server with EXPOSE_RAW_DESCRIPTIONS=true, or this flag has no effect.")

    configured = {m.name: m for m in load_models()}
    names = _csv(args.models) or [n for n, m in configured.items() if available(m)]
    unknown = [n for n in names if n not in configured]
    if unknown:
        print(f"Unknown model(s): {', '.join(unknown)}. Configured: {', '.join(configured)}", file=sys.stderr)
        return 2

    intents = load_intents(_csv(args.intents))
    if args.injection:
        intents += injection_intents()
    if args.limit:
        intents = intents[:args.limit]
    if not intents:
        print("No intents selected.", file=sys.stderr)
        return 2

    cases = {name: run_model(args.base_url, name, intents, args.timeout, delay=args.delay) for name in names}
    json_files, summary = write_reports(cases, configured)
    print(summary.read_text())
    print("Wrote:", *json_files, summary, sep="\n  ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
