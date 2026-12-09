"""site/data.json: every number the companion site shows, read from the result files.

cd backend && uv run python -m erp_ask.eval.site_data      (or: make site)
Runs on the host, reads files only (no database, no LLM).
Inputs: eval/results/**/*.json, eval/data/own_erp.jsonl,
eval/results/app-usage.json (make site-usage), config/pricing.yaml and config/models.yaml.
Hand-made findings (failure classes, BEAVER breadth) come from the analysis notes named beside them.
"""

import json
from typing import Any

from erp_ask.eval.charts import RESULTS, ROOT, latest
from erp_ask.eval.site_data_bench import benchmarks, bird, cost

OUT = ROOT / "site" / "data.json"
SUMMARY_KEYS = ("ex", "recall_5", "complete_set", "correct_refusal", "context_tokens",
                "cost_inr_per_q", "p50_ms", "p95_ms", "valid_sql")  # fmt: skip
TRACE_ID = "q04"
# Questions whose gold tables light up on the table map and the schema diagram.
HAYSTACK = ("q01", "q04", "q05", "q10", "q71", "q74", "q84")

# eval/results/failure-analysis.md: the 14 dev questions the app got wrong, checked by hand.
# also_full_schema = how many of them also fail when the model sees all 522 tables.
FAILURES = [
    {"cause": "Adds a filter the question did not ask for", "n": 6, "also_full_schema": 5,
     "retrieval": False, "example": "“How many sales orders does each salesperson have?”",
     "detail": "The SQL adds state = 'sale' (confirmed only). The gold answer counts every order."},
    {"cause": "A business rule overrides the question's wording", "n": 2, "also_full_schema": 1,
     "retrieval": False, "example": "“Which delivery orders are neither done nor cancelled yet?”",
     "detail": "The glossary's “waiting” states (confirmed, waiting, assigned) were used "
               "instead of NOT IN ('done','cancel'), which leaves out drafts."},
    {"cause": "Ambiguous amount or output format", "n": 2, "also_full_schema": 1,
     "retrieval": False, "example": "“Total of confirmed sales per customer country”",
     "detail": "Used amount_untaxed where the gold uses amount_total."},
    {"cause": "Right tables, wrong source of truth", "n": 2, "also_full_schema": 2,
     "retrieval": False, "example": "“Products we have bought from more than one vendor”",
     "detail": "Used vendor price lists (product_supplierinfo) instead of purchase order lines."},
    {"cause": "A needed table was not retrieved", "n": 2, "also_full_schema": 0,
     "retrieval": True, "example": "“Total debit per account type”",
     "detail": "account_account was not among the selected tables; the model refused to answer."},
]  # fmt: skip


def compact(data: dict[str, Any]) -> dict[str, Any]:
    s = data["summary"]
    out = {k: round(float(s[k]["mean"]), 4) for k in SUMMARY_KEYS if k in s}
    out["ex_std"] = round(float(s["ex"]["std"]), 4)
    out["runs"] = data["runs"]
    out["questions"] = data["questions"]
    return out


def configs(pattern: str) -> dict[str, dict[str, Any]]:
    return {name: compact(d) for name, d in latest(pattern).items()}


def suite_counts() -> dict[str, int]:
    rows = [json.loads(x) for x in (ROOT / "eval/data/own_erp.jsonl").read_text().splitlines() if x]
    counts: dict[str, int] = {}
    for r in rows:
        key = f"{r['split']}_{'answerable' if r.get('answerable', True) else 'unanswerable'}"
        counts[key] = counts.get(key, 0) + 1
    return counts


def trace() -> dict[str, Any]:
    """One real question end to end: the app pipeline's answer on the dev split."""
    rows = [json.loads(x) for x in (ROOT / "eval/data/own_erp.jsonl").read_text().splitlines() if x]
    question = next(r for r in rows if r["id"] == TRACE_ID)
    run = latest("own-erp__*.json")["full_llmrerank"]
    result = next(r for r in run["results"][0] if r["id"] == TRACE_ID)
    keep = ("id", "question", "gold_tables")
    return {**{k: question[k] for k in keep if k in question},
            **{k: result[k] for k in ("sql", "correct", "context_tables", "context_tokens",
                                      "cost_inr", "latency_ms", "recall")}}  # fmt: skip


def haystack() -> list[dict[str, Any]]:
    rows = [json.loads(x) for x in (ROOT / "eval/data/own_erp.jsonl").read_text().splitlines() if x]
    return [{k: r[k] for k in ("id", "question", "gold_tables", "domain")}
            for r in rows if r["id"] in HAYSTACK]  # fmt: skip


def gold_counts() -> dict[str, int]:
    """table -> number of answerable questions whose gold SQL uses it."""
    rows = [json.loads(x) for x in (ROOT / "eval/data/own_erp.jsonl").read_text().splitlines() if x]
    counts: dict[str, int] = {}
    for r in rows:
        for t in r["gold_tables"] if r.get("answerable", True) else []:
            counts[t] = counts.get(t, 0) + 1
    return counts


def own_erp() -> dict[str, Any]:
    archive = json.loads(
        (RESULTS / "p1-archive/own-erp__dense_names__20261208T001524Z.json").read_text()
    )
    usage = json.loads((RESULTS / "app-usage.json").read_text())
    return {
        "tables": usage["cards"]["table"],
        "rules": usage["cards"].get("glossary", 0),
        "examples": usage["cards"].get("example", 0),
        "suite": suite_counts(),
        "dev": configs("own-erp__*.json"),
        "dev_v2": configs("prompt-v2/*.json"),
        "test": configs("test-split/*.json"),
        "test_v2": configs("test-split/prompt-v2/*.json"),
        "unguarded_dense_names_ex": round(float(archive["summary"]["ex"]["mean"]), 4),
        "failures": FAILURES,
        "table_map": usage["odoo_tables"],
        "haystack": haystack(),
        "gold_counts": gold_counts(),
        "trace": trace(),
    }


def main() -> None:
    data = {"own_erp": own_erp(), "bench": benchmarks(), "cost": cost(), "bird": bird()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
