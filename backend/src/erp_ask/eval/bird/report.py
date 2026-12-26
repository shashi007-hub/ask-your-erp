"""Summarises eval/results/bird/minidev-<release>/*.jsonl into eval/results/bird-minidev.json
(2024, read by the site) or bird-minidev-<release>.json.

python -m erp_ask.eval.bird.report [--release 2024]
"""

import argparse
import json
from collections import defaultdict
from collections.abc import Callable
from statistics import median, quantiles
from typing import Any

from erp_ask.eval.bird.cli import out_dir
from erp_ask.eval.bird.suite import RELEASES
from erp_ask.settings import REPO_ROOT

Rec = dict[str, Any]
DIFFICULTIES = ("simple", "moderate", "challenging")


def rate(recs: list[Rec], test: Callable[[Rec], bool]) -> float:
    return round(sum(map(test, recs)) / len(recs), 4) if recs else 0.0


def summary(recs: list[Rec]) -> Rec:
    ms = [r["latency_ms"] for r in recs]
    wrong = [r for r in recs if not r["strict"]]
    return {
        "n": len(recs),
        "strict": rate(recs, lambda r: r["strict"]),
        "lenient": rate(recs, lambda r: r["lenient"]),
        "valid_sql": rate(recs, lambda r: r["valid_sql"]),
        "refused": rate(recs, lambda r: r["status"] == "refused"),
        "complete_set": rate(recs, lambda r: r["complete_set"]),
        "tables_shown": round(sum(r["context_tables"] for r in recs) / max(len(recs), 1), 2),
        "retried": rate(recs, lambda r: r["attempts"] > 1),
        "cost_inr": round(sum(r["cost_inr"] for r in recs) / max(len(recs), 1), 5),
        "p50_ms": int(median(ms)) if ms else 0,
        "p95_ms": int(quantiles(ms, n=20)[-1]) if len(ms) > 1 else 0,
        # Why the wrong ones are wrong: a gold table was missing from the prompt, or it was not.
        "wrong_table_missing": len([r for r in wrong if not r["complete_set"]]),
        "wrong_tables_present": len([r for r in wrong if r["complete_set"]]),
        "by_difficulty": {
            d: rate([r for r in recs if r["difficulty"] == d], lambda r: r["strict"])
            for d in DIFFICULTIES
        },
        "by_db": {
            db: rate([r for r in recs if r["db_id"] == db], lambda r: r["strict"])
            for db in sorted({r["db_id"] for r in recs})
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="erp-bird-report")
    parser.add_argument("--release", choices=sorted(RELEASES), default="2024")
    release = parser.parse_args().release
    out_path = out_dir(release)
    suffix = "" if release == "2024" else f"-{release}"
    summary_path = REPO_ROOT / "eval" / "results" / f"bird-minidev{suffix}.json"
    runs: dict[str, list[Rec]] = defaultdict(list)
    for path in sorted(out_path.glob("*__*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line:
                runs[path.stem].append(json.loads(line))
    index_cost = out_path / "index-cost.json"
    gold = json.loads((out_path / "gold-check.json").read_text(encoding="utf-8"))
    out = {
        "release": release,
        "questions": len(gold),
        "gold_ok": len([g for g in gold.values() if "error" not in g]),
        "difficulty_counts": {},
        "index": json.loads(index_cost.read_text(encoding="utf-8")) if index_cost.exists() else {},
        "runs": {name: summary(recs) for name, recs in runs.items()},
    }
    any_run = next(iter(runs.values()), [])
    out["difficulty_counts"] = {
        d: len([r for r in any_run if r["difficulty"] == d]) for d in DIFFICULTIES
    }
    summary_path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for name, s in out["runs"].items():
        print(
            f"{name:32} n={s['n']:4} strict={s['strict']:.3f} lenient={s['lenient']:.3f} "
            f"complete={s['complete_set']:.3f} ₹/q={s['cost_inr']:.4f} p50={s['p50_ms']}ms"
        )


if __name__ == "__main__":
    main()
