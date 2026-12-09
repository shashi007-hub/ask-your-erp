"""External benchmarks and cost sections of site/data.json (see site_data.py)."""

import json
from collections import Counter
from typing import Any

import yaml

from erp_ask.eval.charts import RESULTS, ROOT
from erp_ask.eval.charts_bench import load_bench

BENCH_DATA = ROOT / "eval/data/external/sql-schema-retrieval"
SUBSETS = ("spider", "bird", "livesqlbench_large_table", "beaver")
SYSTEM_METHODS = ("hybrid", "hybrid+bge", "hybrid+llm")

# eval/results/beaver-analysis.md §2: recall@10 by how many tables the gold SQL needs.
BEAVER_BREADTH = [
    {"gold_tables": "1-2", "questions": 21, "recall10": 0.95},
    {"gold_tables": "3-4", "questions": 123, "recall10": 0.73},
    {"gold_tables": "5-6", "questions": 39, "recall10": 0.61},
    {"gold_tables": "7+", "questions": 26, "recall10": 0.38},
]


def dataset_stats(subset: str) -> dict[str, Any]:
    folder = BENCH_DATA / subset
    ids = [json.loads(x)["_id"] for x in (folder / "corpus.jsonl").read_text().splitlines() if x]
    per_db = Counter(i.split("__", 1)[0] for i in ids)
    qrels = (folder / "qrels" / "test.tsv").read_text().splitlines()[1:]
    gold = Counter(line.split("\t")[0] for line in qrels if float(line.split("\t")[2]) > 0)
    return {
        "tables": len(ids),
        "databases": len(per_db),
        "max_tables_per_db": max(per_db.values()),
        "queries": len(gold),
        "avg_gold_tables": round(sum(gold.values()) / len(gold), 2),
    }


def system(subset: str) -> dict[str, Any]:
    data = json.loads((RESULTS / f"schema-system__{subset}.json").read_text())
    out: dict[str, Any] = {"sample": data["sample"]}
    for variant, res in data["results"].items():
        out[variant] = {
            "kept": res["llm_kept"],
            "recall": {
                m: [res[f"{m}:recall@{k}"] for k in (10, 20, 30, 40)] for m in SYSTEM_METHODS
            },
            "joins": {m: res[f"{m}:joins_generic"] for m in SYSTEM_METHODS},
            "joins_control": {m: res[f"{m}:same_size_generic"] for m in SYSTEM_METHODS},
            "joins_added": {m: res[f"{m}:added_generic"] for m in SYSTEM_METHODS},
        }
    return out


def recall10(results: dict[str, Any], methods: tuple[str, ...]) -> dict[str, float]:
    return {m: results[m]["recall@10"] for m in methods if m in results}


def benchmarks() -> dict[str, Any]:
    bare, cards = load_bench()
    pick = ("bm25", "dense", "hybrid", "hybrid+bge", "hybrid+llm")
    return {
        "stats": {s: dataset_stats(s) for s in SUBSETS},
        "bare": {s: recall10(bare.get(s, {}), pick) for s in SUBSETS},
        "cards": {s: recall10(cards[s], pick) for s in SUBSETS if s in cards},
        "system": {s: system(s) for s in ("livesqlbench_large_table", "beaver")},
        "beaver_breadth": BEAVER_BREADTH,
    }


def prices() -> dict[str, Any]:
    book = yaml.safe_load((ROOT / "config/pricing.yaml").read_text())
    roles = yaml.safe_load((ROOT / "config/models.yaml").read_text())["roles"]
    used = {r["model"] for r in roles.values()}
    latest = {m: entries[-1] for m, entries in book["prices"].items() if m in used}
    eur = book["display_rates"]["EUR"]
    return {
        "eur": {"inr_per_unit": float(eur["inr_per_unit"]), "as_of": str(eur["as_of"])},
        "roles": {role: r["model"] for role, r in roles.items()},
        "per_million_inr": {
            m: {k: float(p[k]) for k in ("input", "cached_input", "output")}
            for m, p in latest.items()
        },
    }


def cost() -> dict[str, Any]:
    usage = json.loads((RESULTS / "app-usage.json").read_text())
    describe = next(s for s in usage["steps"] if s["step"] == "describe_schema")
    beaver = json.loads((RESULTS / "schema-cost__beaver.json").read_text())
    return {
        "prices": prices(),
        "app_steps": [s for s in usage["steps"] if s["step"] != "describe_schema"],
        "app_questions": usage["questions"],
        "odoo_index_inr": round(describe["calls"] * describe["inr"], 2),
        "odoo_index_calls": describe["calls"],
        "usage_taken_at": usage["taken_at"],
        "beaver_prompt": beaver["results"],
        "beaver_sql_output_tokens": beaver["sql_output_tokens"],
        # eval/results/beaver-cost.md §2 and §4 (llm_calls of the 2026-12-08 top-up run).
        "beaver_rerank": {"inr": 0.0289, "p50_s": 1.7, "p95_s": 3.2, "prompt_tokens": 1860},
        "beaver_bge_s": 65,
        "beaver_index_inr": 3.5,
        "free": 0,  # local models: shown as ₹0 / €0 by the currency toggle
    }


# BIRD Mini-Dev README (github.com/bird-bench/mini_dev, 2024 release): PostgreSQL EX, whole schema
# plus hints. Those runs used the June 2024 annotations; ours uses the corrected 2026 release.
BIRD_PUBLISHED = [("GPT-4", 0.358), ("GPT-4 Turbo", 0.36), ("GPT-3.5 Turbo", 0.274)]


def bird() -> dict[str, Any]:
    path = RESULTS / "bird-minidev.json"
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    data["published"] = [{"model": m, "ex": ex} for m, ex in BIRD_PUBLISHED]
    return data
