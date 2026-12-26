"""Summarises eval/results/livesqlbench/*.jsonl into eval/results/livesqlbench-large.json.

python -m erp_ask.eval.livesqlbench.report
"""

import json
from collections.abc import Callable
from statistics import median, quantiles
from typing import Any

from erp_ask.eval.livesqlbench.cli import CONFIGS, OUT
from erp_ask.settings import REPO_ROOT

Rec = dict[str, Any]
SUMMARY = REPO_ROOT / "eval" / "results" / "livesqlbench-large.json"


def rate(recs: list[Rec], test: Callable[[Rec], bool]) -> float:
    return round(sum(map(test, recs)) / len(recs), 4) if recs else 0.0


def summary(recs: list[Rec]) -> Rec:
    ms = [r["latency_ms"] for r in recs]
    wrong = [r for r in recs if not r["ex"]]
    return {
        "n": len(recs),
        "ex": rate(recs, lambda r: r["ex"]),
        "valid_sql": rate(recs, lambda r: r["valid_sql"]),
        "refused": rate(recs, lambda r: r["status"] == "refused"),
        "complete_set": rate(recs, lambda r: r["complete_set"]),
        "tables_shown": round(sum(r["context_tables"] for r in recs) / max(len(recs), 1), 2),
        "retried": rate(recs, lambda r: r["attempts"] > 1),
        "cost_inr": round(sum(r["cost_inr"] for r in recs) / max(len(recs), 1), 5),
        "p50_ms": int(median(ms)) if ms else 0,
        "p95_ms": int(quantiles(ms, n=20)[-1]) if len(ms) > 1 else 0,
        "wrong_table_missing": len([r for r in wrong if not r["complete_set"]]),
        "wrong_tables_present": len([r for r in wrong if r["complete_set"]]),
        "by_db": {
            db: rate([r for r in recs if r["db_id"] == db], lambda r: r["ex"])
            for db in sorted({r["db_id"] for r in recs})
        },
    }


def main() -> None:
    runs: dict[str, list[Rec]] = {}
    for name in CONFIGS:
        path = OUT / f"{name}.jsonl"
        if path.exists():
            lines = path.read_text(encoding="utf-8").splitlines()
            runs[name] = [json.loads(line) for line in lines if line]
    gold_path = OUT / "gold-check.json"
    gold = json.loads(gold_path.read_text(encoding="utf-8")) if gold_path.exists() else {}
    summaries = {name: summary(recs) for name, recs in runs.items()}
    out = {
        "tasks": len(gold),
        "gold_empty": len([g for g in gold.values() if g.get("rows") == 0]),
        "runs": summaries,
    }
    SUMMARY.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for name, s in summaries.items():
        print(
            f"{name:22} n={s['n']:4} EX={s['ex']:.3f} complete={s['complete_set']:.3f} "
            f"tables={s['tables_shown']:5.1f} ₹/q={s['cost_inr']:.4f} p50={s['p50_ms']}ms"
        )


if __name__ == "__main__":
    main()
