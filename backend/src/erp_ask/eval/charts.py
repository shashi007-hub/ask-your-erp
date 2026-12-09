"""Build eval/results/charts/index.html from the result JSON files (stdlib only, no plotting lib).

PYTHONPATH=backend/src python3 -m erp_ask.eval.charts   (or: make charts)
Horizontal bars, one axis per chart, value at each bar tip, hover tooltips, a table per chart.
"""

import glob
import json
from pathlib import Path
from typing import Any

from erp_ask.eval.charts_bench import bench_charts, system_charts
from erp_ask.eval.charts_render import Row, bars

ROOT = Path(__file__).resolve().parents[4]
RESULTS = ROOT / "eval" / "results"
OUT = RESULTS / "charts" / "index.html"
LADDER = [
    "full_schema", "dense_names", "dense_cards", "hybrid", "hybrid_rerank", "hybrid_llmrerank",
    "joins", "rules", "examples", "full", "full_llmrerank",
]  # fmt: skip


def latest(pattern: str) -> dict[str, dict[str, Any]]:
    """config name -> newest result file matching the pattern."""
    found: dict[str, dict[str, Any]] = {}
    for path in sorted(glob.glob(str(RESULTS / pattern))):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        found[data["config"]["name"]] = data
    return found


def metric(data: dict[str, Any], key: str, scale: float = 1.0) -> float:
    return float(data["summary"][key]["mean"]) * scale


def own_erp_charts() -> list[str]:
    dev = latest("own-erp__*.json")
    rows = [c for c in LADDER if c in dev]
    out = [
        bars(
            "Own ERP · answer accuracy (EX) by pipeline",
            "Dev split, 58 answerable questions, mean of "
            "3 runs. Each row adds one piece; full_schema sends all 522 tables.",
            ["EX"],
            [(c, [metric(dev[c], "ex", 100)]) for c in rows],
            ".1f",
            "%",
        ),
        bars(
            "Own ERP · table recall@5",
            "Share of gold tables in the top 5 retrieved. full_schema does not retrieve.",
            ["Recall@5"],
            [(c, [metric(dev[c], "recall_5", 100)]) for c in rows if c != "full_schema"],
            ".1f",
            "%",
        ),
        bars(
            "Own ERP · context sent to the SQL writer",
            "Average prompt tokens of schema context.",
            ["Tokens"],
            [(c, [metric(dev[c], "context_tokens")]) for c in rows],
            ",.0f",
        ),
        bars(
            "Own ERP · cost per question",
            "₹, mean of 3 runs. Depends on run order (prompt caching); see ablation-notes.md.",
            ["₹ / question"],
            [(c, [metric(dev[c], "cost_inr_per_q")]) for c in rows],
            ".3f",
        ),
        bars(
            "Own ERP · median latency",
            "Seconds, p50. bge rows hide CPU time behind the score "
            "cache; full_llmrerank measured under load.",
            ["p50"],
            [(c, [metric(dev[c], "p50_ms", 0.001)]) for c in rows],
            ".1f",
            " s",
        ),
    ]
    test = latest("test-split/*.json")
    out.append(
        bars(
            "Held-out test split · answer accuracy",
            "30 unseen questions (27 answerable), one run each, config frozen at the end of P3.",
            ["EX"],
            [(c, [metric(d, "ex", 100)]) for c, d in test.items()],
            ".1f",
            "%",
        )
    )
    v2 = latest("prompt-v2/*.json")
    pairs: list[Row] = [
        (c, [metric(dev[c], "ex", 100), metric(v2[c], "ex", 100)]) for c in v2 if c in dev
    ]
    out.append(
        bars(
            "Prompt v1 vs v2 · answer accuracy",
            "Dev split, 3 runs. v2: filter only what the question asks for.",
            ["Prompt v1", "Prompt v2"],
            pairs,
            ".1f",
            "%",
        )
    )
    return out


STYLE = (Path(__file__).parent / "charts.css").read_text(encoding="utf-8")


def test_v2_chart() -> list[str]:
    frozen = latest("test-split/*.json").get("full_llmrerank")
    second = latest("test-split/prompt-v2/*.json").get("full_llmrerank")
    if not frozen or not second:
        return []
    rows: list[Row] = [
        ("full_llmrerank (app)", [metric(frozen, "ex", 100), metric(second, "ex", 100)])
    ]
    note = "27 answerable questions. v1 is the blind run; v2 is a disclosed second look."
    title = "Held-out test split · prompt v1 vs v2 (app)"
    return [bars(title, note, ["Prompt v1 (blind)", "Prompt v2 (second look)"], rows, ".1f", "%")]


def main() -> None:
    sections = own_erp_charts() + test_v2_chart() + bench_charts() + system_charts()
    title = "Ask Your ERP · evaluation charts"
    page = (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>'
        f"<style>{STYLE}</style></head><body><main><h1>{title}</h1>{''.join(sections)}</main>"
        "</body></html>"
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print(OUT, len(sections), "charts")


if __name__ == "__main__":
    main()
