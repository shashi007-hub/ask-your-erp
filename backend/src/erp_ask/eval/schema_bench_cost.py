"""What would the SQL writer's prompt cost on a benchmark schema at top 10/20/30/40 tables?

No LLM calls: ranks every question with hybrid search (local embeddings, BM25), renders the kept
tables the way the app's SQL prompt does (`table(col, col, ...)`, optionally with sample rows),
estimates tokens like the app (4 chars per token) and prices them from config/pricing.yaml.

python -m erp_ask.eval.schema_bench_cost --subset beaver
"""

import argparse
import asyncio
import json
import statistics
from collections import defaultdict
from datetime import date

from erp_ask.container import build_container
from erp_ask.eval.schema_bench import DATA, BenchQuery, keys
from erp_ask.eval.schema_bench_joins import recall
from erp_ask.eval.schema_bench_run import DenseIndex, strategies
from erp_ask.eval.schema_bench_system import variants
from erp_ask.llm.client import Usage
from erp_ask.llm.pricing import PriceBook
from erp_ask.llm.prompt_loader import load_prompt
from erp_ask.llm.tokens import estimate_tokens
from erp_ask.settings import REPO_ROOT, Settings

CUTS = (10, 20, 30, 40)
SAMPLE_ROWS = 3
SQL_OUTPUT_TOKENS = 75  # average completion of the app's generate_sql calls (llm_calls table)
FORMATS = ("columns", "columns+rows")


def table_blocks(subset: str) -> dict[str, dict[str, str]]:
    """format -> doc id -> the table as the SQL writer would see it (full table, not truncated)."""
    out: dict[str, dict[str, str]] = {f: {} for f in FORMATS}
    for line in (DATA / subset / "corpus.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        rows = d["text"].splitlines()
        cols = [c.strip() for c in rows[0].strip("| ").split("|")] if rows else []
        head = f"{d['_id'].split('__', 1)[1]}({', '.join(cols)})"
        out["columns"][d["_id"]] = head
        out["columns+rows"][d["_id"]] = "\n".join([head, *rows[2 : 2 + SAMPLE_ROWS]])
    return out


def overhead_tokens(question: str) -> int:
    messages = load_prompt("generate_sql").render(schema="", question=question, feedback="")
    return sum(estimate_tokens(m.content) for m in messages)


def sql_cost(prompt_tokens: int, prices: PriceBook, model: str) -> float:
    usage = Usage(prompt_tokens=prompt_tokens, completion_tokens=SQL_OUTPUT_TOKENS)
    return float(prices.cost_inr(model, usage, date.today()))


async def measure(subset: str) -> dict[str, object]:
    settings = Settings(llm_call_source="eval")
    container = build_container(settings)
    prices = PriceBook.load(REPO_ROOT / "config" / "pricing.yaml")
    model = container.models.request("generate_sql", (), "-", None).model
    blocks = table_blocks(subset)
    rows: dict[str, list[float]] = defaultdict(list)
    try:
        cards = variants(subset)["cards"]
        dense = await asyncio.to_thread(DenseIndex, cards, container.index.embedder)
        hybrid = strategies(cards, cards, dense, container.index.schema.rerankers)["hybrid"]
        for q in cards.queries:
            ranking = keys(await hybrid(q))
            score_question(rows, q, ranking, [c.key for c in cards.docs[q.db]], blocks, prices,
                           model)  # fmt: skip
    finally:
        await container.aclose()
    summary = {k: round(statistics.fmean(v), 4) for k, v in rows.items()}
    return {"subset": subset, "queries": len(cards.queries), "sql_model": model,
            "sql_output_tokens": SQL_OUTPUT_TOKENS, "results": summary}  # fmt: skip


def score_question(
    rows: dict[str, list[float]],
    q: BenchQuery,
    ranking: list[str],
    whole_db: list[str],
    blocks: dict[str, dict[str, str]],
    prices: PriceBook,
    model: str,
) -> None:
    base = overhead_tokens(q.text)
    cuts: dict[str, list[str]] = {f"top{k}": ranking[:k] for k in CUTS}
    cuts["all"] = whole_db
    for cut, tables in cuts.items():
        rows[f"{cut}:tables"].append(len(tables))
        rows[f"{cut}:recall"].append(recall(tables, q))
        for fmt in FORMATS:
            tokens = base + estimate_tokens("\n".join(blocks[fmt][t] for t in tables))
            rows[f"{cut}:{fmt}:prompt_tokens"].append(tokens)
            rows[f"{cut}:{fmt}:inr"].append(sql_cost(tokens, prices, model))


def main() -> None:
    parser = argparse.ArgumentParser(prog="schema-bench-cost")
    parser.add_argument("--subset", default="beaver")
    args = parser.parse_args()
    payload = asyncio.run(measure(args.subset))
    path = REPO_ROOT / "eval" / "results" / f"schema-cost__{args.subset}.json"
    path.write_text(json.dumps(payload, indent=1))
    print(json.dumps(payload["results"], indent=1))
    print(path)


if __name__ == "__main__":
    main()
