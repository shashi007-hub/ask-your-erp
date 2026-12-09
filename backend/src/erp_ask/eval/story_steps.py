"""Data for each step of the evaluation story (accuracy and recall only), read from result files."""

import json
from typing import Any

from erp_ask.eval.charts import RESULTS, latest, metric
from erp_ask.eval.charts_bench import load_bench
from erp_ask.eval.charts_render import Row

LABELS = {
    "full_schema": "All 522 tables in the prompt", "dense_names": "Search table names",
    "dense_cards": "Search schema cards", "hybrid": "+ keyword search (hybrid)",
    "hybrid_rerank": "+ bge reranker", "hybrid_llmrerank": "LLM reranker instead of bge",
    "joins": "+ join conditions", "rules": "+ business rules",
    "examples": "+ worked examples", "full": "+ self-correction",
    "full_llmrerank": "App: LLM reranker",
}  # fmt: skip
NAMES = {"spider": "Spider", "bird": "BIRD", "livesqlbench_table": "LiveSQLBench",
         "livesqlbench_large_table": "LiveSQLBench-large", "beaver": "BEAVER"}  # fmt: skip


def ladder() -> list[Row]:
    dev = latest("own-erp__*.json")
    return [(LABELS[c], [metric(dev[c], "ex", 100)]) for c in LABELS if c in dev]


def prompt_fix() -> list[Row]:
    dev, v2 = latest("own-erp__*.json"), latest("prompt-v2/*.json")
    return [(LABELS[c], [metric(dev[c], "ex", 100), metric(v2[c], "ex", 100)]) for c in v2]


def unseen() -> list[Row]:
    test, v2 = latest("test-split/*.json"), latest("test-split/prompt-v2/*.json")
    rows: list[Row] = [(LABELS.get(c, c), [metric(d, "ex", 100)]) for c, d in test.items()]
    if "full_llmrerank" in v2:
        rows.append(("App + prompt v2 (second look)", [metric(v2["full_llmrerank"], "ex", 100)]))
    return rows


def bare_overview() -> list[Row]:
    bare, _ = load_bench()
    return [(NAMES[ds], [bare[ds]["hybrid"]["recall@10"] * 100,
                         max(v["recall@10"] for v in bare[ds].values()) * 100])
            for ds in NAMES if ds in bare]  # fmt: skip


def with_cards(ds: str) -> list[Row]:
    bare, cards = load_bench()
    methods = {"bm25": "Keyword", "dense": "Vector", "hybrid": "Hybrid",
               "hybrid+bge": "Hybrid + bge", "hybrid+llm": "Hybrid + LLM reranker"}  # fmt: skip
    return [(name, [bare[ds][m]["recall@10"] * 100, cards[ds][m]["recall@10"] * 100])
            for m, name in methods.items() if m in cards.get(ds, {})]  # fmt: skip


def system() -> dict[str, Any]:
    path = RESULTS / "schema-system__livesqlbench_large_table.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))["results"]
    return data


def cutoffs(variant: str = "cards") -> list[Row]:
    res = system()[variant]
    names = {
        "hybrid": "Hybrid",
        "hybrid+bge": "Hybrid + bge",
        "hybrid+llm": "Hybrid + LLM (topped up)",
    }
    return [(n, [res[f"{m}:recall@{k}"] * 100 for k in (10, 20, 40)]) for m, n in names.items()]


def joins_and_docs() -> list[Row]:
    res = system()
    return [(f"{name} · {variant}", [res[variant][f"{m}:recall@10"] * 100,
                                     res[variant][f"{m}:joins_generic"] * 100,
                                     res[variant][f"{m}:same_size_generic"] * 100])
            for variant in res
            for m, name in (("hybrid", "Hybrid"), ("hybrid+bge", "bge"))]  # fmt: skip


def journey() -> list[Row]:
    bare, cards = load_bench()
    ds, res = "livesqlbench_large_table", system()["cards"]
    return [
        ("Bare documents, hybrid", [bare[ds]["hybrid"]["recall@10"] * 100]),
        ("+ generated cards", [cards[ds]["hybrid"]["recall@10"] * 100]),
        ("+ LLM reranker, topped up", [res["hybrid+llm:recall@10"] * 100]),
        ("+ keep the top 20", [res["hybrid+llm:recall@20"] * 100]),
    ]


def beaver_breadth() -> list[Row]:
    """Recall@10 by how many tables the question needs (from eval/.cache/beaver_misses.json)."""
    path = RESULTS.parent / ".cache" / "beaver_misses.json"
    if not path.exists():
        return []
    groups: dict[str, list[float]] = {"1-2 tables": [], "3-4": [], "5-6": [], "7 or more": []}
    for q in json.loads(path.read_text(encoding="utf-8")):
        hit = sum(1 for g in q["gold"] if q["rank"][g] and q["rank"][g] <= 10) / len(q["gold"])
        n = len(q["gold"])
        key = "1-2 tables" if n <= 2 else "3-4" if n <= 4 else "5-6" if n <= 6 else "7 or more"
        groups[key].append(hit)
    return [(k, [100 * sum(v) / len(v)]) for k, v in groups.items() if v]
