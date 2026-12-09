"""Aggregates scored runs into ablation metrics and the eval/results/ablation.md table."""

import statistics
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from erp_ask.eval.scoring import QuestionScore


def run_metrics(scores: Sequence[QuestionScore]) -> dict[str, float]:
    answerable = [s for s in scores if s.answerable]
    refusals = [s for s in scores if not s.answerable]
    latencies = sorted(s.latency_ms for s in scores) or [0]
    return {
        "ex": _rate(answerable, lambda s: s.correct),
        "recall_5": _mean(s.recall["5"] for s in answerable),
        "recall_10": _mean(s.recall["10"] for s in answerable),
        "recall_20": _mean(s.recall["20"] for s in answerable),
        "complete_set": _rate(answerable, lambda s: s.complete_set),
        "valid_sql": _rate(answerable, lambda s: s.valid_sql),
        "correct_refusal": _rate(refusals, lambda s: s.correct),
        "context_tables": _mean(s.context_tables for s in scores),
        "context_tokens": _mean(s.context_tokens for s in scores),
        "cost_inr_per_q": _mean(s.cost_inr for s in scores),
        "p50_ms": float(latencies[len(latencies) // 2]),
        "p95_ms": float(latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]),
    }


def summarize_runs(runs: Sequence[Sequence[QuestionScore]]) -> dict[str, dict[str, float]]:
    """Mean and spread (population std-dev) of each metric across repeated runs."""
    per_run = [run_metrics(r) for r in runs]
    return {
        key: {
            "mean": statistics.fmean(m[key] for m in per_run),
            "std": statistics.pstdev(m[key] for m in per_run),
        }
        for key in per_run[0]
    }


def failure_counts(runs: Sequence[Sequence[QuestionScore]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for run in runs:
        for s in run:
            if s.failure:
                counts[s.failure] = counts.get(s.failure, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


def runs_json(runs: Sequence[Sequence[QuestionScore]]) -> list[list[dict[str, Any]]]:
    return [[asdict(s) for s in run] for run in runs]


COLUMNS = [
    ("EX", "ex", "pct"),
    ("Recall@5", "recall_5", "pct"),
    ("Recall@10", "recall_10", "pct"),
    ("Complete set", "complete_set", "pct"),
    ("Valid SQL", "valid_sql", "pct"),
    ("Correct refusal", "correct_refusal", "pct"),
    ("Context tokens", "context_tokens", "int"),
    ("₹ / question", "cost_inr_per_q", "inr"),
    ("p50 s", "p50_ms", "sec"),
    ("p95 s", "p95_ms", "sec"),
]


LADDER = [
    "full_schema",
    "dense_names",
    "dense_cards",
    "hybrid",
    "hybrid_rerank",
    "hybrid_llmrerank",
    "joins",
    "rules",
    "examples",
    "full",
    "full_llmrerank",
]  # docs/07-evaluation.md row order
UNRANKED = {"full_schema"}  # sends every table: recall@k has no meaning


def markdown_table(results: Sequence[dict[str, Any]]) -> str:
    rank = {name: i for i, name in enumerate(LADDER)}
    results = sorted(results, key=lambda r: (rank.get(r["config"]["name"], 99), r["created_at"]))
    header = "| # | Config | Runs | " + " | ".join(c[0] for c in COLUMNS) + " |"
    lines = [header, "|" + " --- |" * (len(COLUMNS) + 3)]
    for i, r in enumerate(results, 1):
        unranked = r["config"].get("retrieval") in UNRANKED
        cells = [
            "n/a" if unranked and key.startswith("recall_") else _cell(r["summary"][key], kind)
            for _, key, kind in COLUMNS
        ]
        lines.append(f"| {i} | `{r['config']['name']}` | {r['runs']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _cell(metric: dict[str, float], kind: str) -> str:
    mean, std = metric["mean"], metric["std"]
    if kind == "pct":
        return f"{mean * 100:.1f} ± {std * 100:.1f}"
    if kind == "inr":
        return f"₹{mean:.4f}"
    if kind == "sec":
        return f"{mean / 1000:.1f}"
    return f"{mean:,.0f}"


def _rate(items: Sequence[QuestionScore], ok: Any) -> float:
    return sum(1 for s in items if ok(s)) / len(items) if items else 0.0


def _mean(values: Any) -> float:
    values = list(values)
    return statistics.fmean(values) if values else 0.0
