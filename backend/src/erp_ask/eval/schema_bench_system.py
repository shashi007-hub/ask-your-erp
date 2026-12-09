"""The full retrieval system on one external subset: cards (+ official docs) + rerank + join graph.

Per corpus variant ("cards": blind generated cards; "cards+docs": cards written with the official
column notes, columns listed with their meaning), reports:
- recall at the top 10/20/30/40 for hybrid and for each reranker, so a loss at the cut-off shows;
  the hybrid top 40 is what a reranker receives (its ceiling),
- how many tables the LLM reranker keeps (it picks only what it judges necessary),
- join-graph expansion of each method's top 10 (app and generic settings) with a same-size control.

python -m erp_ask.eval.schema_bench_system --subset livesqlbench_large_table
"""

import argparse
import asyncio
import json
import statistics
from collections import defaultdict

from erp_ask.container import build_container
from erp_ask.domain.cards import ScoredCard
from erp_ask.eval.bench_docs import column_notes
from erp_ask.eval.schema_bench import BenchQuery, Subset, keys, load_subset
from erp_ask.eval.schema_bench_joins import TOP, expand, fk_graphs, recall
from erp_ask.eval.schema_bench_run import CARDS, POOL, DenseIndex, strategies
from erp_ask.indexing.join_graph import JoinGraph
from erp_ask.retrieval.rerankers import Reranker
from erp_ask.settings import REPO_ROOT, Settings

CUTS = (10, 20, 30, 40)


def variants(name: str) -> dict[str, Subset]:
    out = {"cards": load_subset(name, cards=json.loads((CARDS / f"{name}.json").read_text()))}
    documented = CARDS / f"{name}.docs.json"
    if documented.exists():
        out["cards+docs"] = load_subset(
            name, cards=json.loads(documented.read_text()), notes=column_notes()
        )
    return out


async def ranked_lists(
    q: BenchQuery, pool: list[str], cards: dict[str, ScoredCard], rerankers: dict[str, Reranker]
) -> tuple[dict[str, list[str]], int]:
    """method -> full ranking of the 40-table pool; and how many tables the LLM kept."""
    scored = [cards[k] for k in pool]
    bge = keys(await rerankers["bge"].rerank(q.text, scored, POOL, None))
    picks = keys(await rerankers["llm"].rerank(q.text, scored, POOL, None))
    llm = picks + [k for k in pool if k not in picks]
    return {"hybrid": pool, "hybrid+bge": bge, "hybrid+llm": llm}, len(picks)


def score(
    rows: dict[str, list[float]],
    method: str,
    ranking: list[str],
    q: BenchQuery,
    graph: JoinGraph | None,
) -> None:
    for cut in CUTS:
        rows[f"{method}:recall@{cut}"].append(recall(ranking[:cut], q))
    for mode in ("app", "generic"):
        joined = expand(ranking, graph, generic=mode == "generic")
        extra = len(joined) - TOP
        rows[f"{method}:joins_{mode}"].append(recall(joined, q))
        rows[f"{method}:same_size_{mode}"].append(recall(ranking[: TOP + extra], q))
        rows[f"{method}:added_{mode}"].append(extra)


async def evaluate(name: str, sample: int) -> dict[str, dict[str, float]]:
    container = build_container(Settings(llm_call_source="eval"))
    results: dict[str, dict[str, float]] = {}
    try:
        graphs, rerankers = fk_graphs(name), container.index.schema.rerankers
        for label, subset in variants(name).items():
            dense = await asyncio.to_thread(DenseIndex, subset, container.index.embedder)
            hybrid = strategies(subset, subset, dense, rerankers)["hybrid"]
            cards = {c.key: ScoredCard(c, 0.0) for db in subset.docs.values() for c in db}
            sampled = subset.queries[:: max(1, len(subset.queries) // sample)][:sample]
            rows: dict[str, list[float]] = defaultdict(list)
            for q in sampled:
                pool = keys(await hybrid(q))
                lists, kept = await ranked_lists(q, pool, cards, rerankers)
                rows["llm_kept"].append(float(kept))
                for method, ranking in lists.items():
                    score(rows, method, ranking, q, graphs.get(q.db))
            results[label] = {k: round(statistics.fmean(v), 4) for k, v in rows.items()}
            results[label]["queries"] = len(sampled)
            print(name, label, json.dumps(results[label]), flush=True)
    finally:
        await container.aclose()
    return results


def main() -> None:
    parser = argparse.ArgumentParser(prog="schema-bench-system")
    parser.add_argument("--subset", default="livesqlbench_large_table")
    parser.add_argument("--sample", type=int, default=40)
    args = parser.parse_args()
    results = asyncio.run(evaluate(args.subset, args.sample))
    path = REPO_ROOT / "eval" / "results" / f"schema-system__{args.subset}.json"
    payload = {"subset": args.subset, "sample": args.sample, "results": results}
    path.write_text(json.dumps(payload, indent=1))
    print(path)


if __name__ == "__main__":
    main()
