"""External-benchmark sections of the eval charts page (bare vs cards, cut-offs, join graph)."""

import glob
import json
from pathlib import Path

from erp_ask.eval.charts_render import Row, bars

RESULTS = Path(__file__).resolve().parents[4] / "eval" / "results"
METHODS = ["bm25", "bm25+names", "dense", "hybrid", "hybrid+bge", "hybrid+llm"]
DATASETS = ["spider", "bird", "livesqlbench_table", "livesqlbench_large_table", "beaver"]


Bench = dict[str, dict[str, dict[str, float]]]  # dataset -> method -> metric -> value


def load_bench() -> tuple[Bench, Bench]:
    """(bare-document results, generated-card results) from the schema-retrieval runs."""
    bare: Bench = {}
    cards: Bench = {}
    files = glob.glob(str(RESULTS / "schema-retrieval__*.json"))
    files += glob.glob(str(RESULTS / "schema-retrieval-cards__*.json"))  # not the -joins files
    for path in sorted(files):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        (cards if data.get("cards") else bare).update(data["results"])
    return bare, cards


def bench_charts() -> list[str]:
    bare, cards = load_bench()
    out = []
    for key, name in (("recall@10", "recall@10"), ("ndcg@10", "nDCG@10")):
        for ds in DATASETS:
            if ds not in bare:
                continue
            series = ["Bare documents", "Generated cards"] if ds in cards else ["Bare documents"]
            rows: list[Row] = []
            for m in METHODS:
                vals = [bare[ds].get(m, {}).get(key)]
                if ds in cards:
                    vals.append(
                        cards[ds]
                        .get(m, cards[ds].get("bm25", {}) if m == "bm25+names" else {})
                        .get(key)
                    )
                if any(v is not None for v in vals):
                    label = m + (" (names only, bare)" if m == "hybrid+llm" else "")
                    rows.append((label, [None if v is None else v * 100 for v in vals]))
            note = "Rerank rows on a 40-question sample." + (
                " Cards: generated blind, names in every card (bm25+names = bm25)."
                if ds in cards
                else ""
            )
            out.append(bars(f"External benchmark · {ds} · {name}", note, series, rows, ".1f", "%"))
    return out


def system_charts() -> list[str]:
    path = RESULTS / "schema-system__livesqlbench_large_table.json"
    if not path.exists():
        return []
    res = json.loads(path.read_text(encoding="utf-8"))["results"]
    methods = {
        "hybrid": "hybrid",
        "hybrid+bge": "hybrid + bge",
        "hybrid+llm": "hybrid + LLM (topped up)",
    }
    cut_rows: list[Row] = [
        (f"{name} · {variant}", [res[variant][f"{m}:recall@{k}"] * 100 for k in (10, 20, 30, 40)])
        for variant in res
        for m, name in methods.items()
    ]
    join_rows: list[Row] = [
        (
            f"{name} · {variant}",
            [
                res[variant][f"{m}:recall@10"] * 100,
                res[variant][f"{m}:joins_generic"] * 100,
                res[variant][f"{m}:same_size_generic"] * 100,
            ],
        )
        for variant in res
        for m, name in methods.items()
    ]
    note = "LiveSQLBench-large, 40-question sample (1 question ≈ 2.5 points). "
    return [
        bars(
            "LiveSQLBench-large · recall at each cut-off",
            note + "The top 40 is the hybrid pool a "
            "reranker receives: the gap to the top 10 is what the cut-off loses.",
            ["Top 10", "Top 20", "Top 30", "Top 40"],
            cut_rows,
            ".1f",
            "%",
        ),
        bars(
            "LiveSQLBench-large · join graph on the top 10",
            note + "Generic FK settings; the "
            "control adds the same number of tables from the ranking instead.",
            ["Top 10", "+ join graph", "Same-size control"],
            join_rows,
            ".1f",
            "%",
        ),
    ]
