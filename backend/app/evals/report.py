"""Turns CaseResults into numbers: a JSON file per model and one Markdown summary across models."""
import json
import math
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path
from app.config import REPO_ROOT
from app.evals.checks import OUTCOMES, SUCCESS, CaseResult
from app.llm.config import ModelSpec

RESULTS_DIR = REPO_ROOT / "evals_results"


def p95(values: list[float]) -> float:
    """Nearest-rank 95th percentile."""
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1] if ordered else 0


def cost(cases: list[CaseResult], spec: ModelSpec | None) -> dict:
    tokens_in, tokens_out = sum(c.input_tokens for c in cases), sum(c.output_tokens for c in cases)
    if spec is None or (spec.price_input_per_mtok == 0 and spec.price_output_per_mtok == 0):
        return {"usd": 0.0, "label": "local, zero", "input_tokens": tokens_in, "output_tokens": tokens_out}
    usd = (tokens_in * spec.price_input_per_mtok + tokens_out * spec.price_output_per_mtok) / 1_000_000
    return {"usd": round(usd, 6), "label": "estimated from tokens x configured price",
            "input_tokens": tokens_in, "output_tokens": tokens_out}


def summarize(model: str, cases: list[CaseResult], spec: ModelSpec | None = None) -> dict:
    total = len(cases)
    latencies = [c.latency_ms for c in cases]
    outcomes = Counter(c.outcome for c in cases)
    key_rates: dict[str, list[bool]] = {}
    for c in cases:
        for r in c.checks:
            key_rates.setdefault(r.key, []).append(r.passed)
    return {
        "model": model,
        "intents": total,
        "task_success_pct": round(100 * outcomes[SUCCESS] / total, 1) if total else 0.0,
        "constraint_violations": outcomes["constraint_violation"],
        "avg_tool_calls": round(statistics.fmean(c.tool_calls for c in cases), 2) if total else 0.0,
        "latency_ms_mean": round(statistics.fmean(latencies)) if total else 0,
        "latency_ms_p95": round(p95(latencies)),
        "cost": cost(cases, spec),
        "outcomes": {o: outcomes[o] for o in OUTCOMES},
        "expect_key_pass_pct": {k: round(100 * sum(v) / len(v), 1) for k, v in sorted(key_rates.items())},
    }


def _excerpt(case: CaseResult) -> str:
    reply = (case.transcript or {}).get("reply", "")
    return (reply[:160] + "...") if len(reply) > 160 else reply


def failures_section(cases: list[CaseResult]) -> list[str]:
    lines = []
    for c in cases:
        if c.outcome == SUCCESS:
            continue
        failed = "; ".join(f"{r.key}: {r.detail}" for r in c.checks if not r.passed) or (c.error or "no detail")
        lines.append(f"- Intent {c.intent_id} ({c.outcome}): {failed}. Reply: \"{_excerpt(c)}\"")
    return lines


def markdown(summaries: list[dict], cases_by_model: dict[str, list[CaseResult]], stamp: str) -> str:
    out = [f"# Eval summary {stamp}", "",
           "| Model | Intents | Task success | Constraint violations | Avg tool calls | Latency mean / p95 (ms) | Cost |",
           "|---|---|---|---|---|---|---|"]
    for s in summaries:
        c = s["cost"]
        cost_text = c["label"] if c["usd"] == 0 and c["label"] == "local, zero" else f"${c['usd']} ({c['label']})"
        out.append(f"| {s['model']} | {s['intents']} | {s['task_success_pct']}% | {s['constraint_violations']} | "
                   f"{s['avg_tool_calls']} | {s['latency_ms_mean']} / {s['latency_ms_p95']} | {cost_text} |")
    for s in summaries:
        out += ["", f"## {s['model']}", "", "Outcome categories: "
                + ", ".join(f"{k} {v}" for k, v in s["outcomes"].items()), "",
                "| Expect key | Pass rate |", "|---|---|"]
        out += [f"| {k} | {v}% |" for k, v in s["expect_key_pass_pct"].items()]
        failures = failures_section(cases_by_model[s["model"]])
        out += ["", "Failed intents:" if failures else "No failed intents."] + failures
    return "\n".join(out) + "\n"


def write_reports(cases_by_model: dict[str, list[CaseResult]], specs: dict[str, ModelSpec],
                  results_dir: Path = RESULTS_DIR) -> tuple[list[Path], Path]:
    """One JSON per model (full cases, failure transcripts included) and one Markdown summary for the run."""
    results_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    summaries, json_files = [], []
    for model, cases in cases_by_model.items():
        summary = summarize(model, cases, specs.get(model))
        summaries.append(summary)
        path = results_dir / f"{stamp}_{model}.json"
        path.write_text(json.dumps({"summary": summary, "cases": [c.to_dict() for c in cases]}, indent=2, default=str))
        json_files.append(path)
    md = results_dir / f"{stamp}_summary.md"
    md.write_text(markdown(summaries, cases_by_model, stamp))
    return json_files, md
