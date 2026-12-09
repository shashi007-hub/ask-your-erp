"""Join-graph expansion on the external benchmark, as the app does it on Odoo (P3 ExpandJoins).

Foreign keys come from each document's full CREATE TABLE text (LiveSQLBench has them; BEAVER, BIRD
and Spider documents do not). After retrieval, the top `terminals` tables are connected through the
graph and any table on those paths is added. Control: plain retrieval given the same number of extra
tables (top 10 + n), so a gain must come from *which* tables the graph adds, not from adding more.

python -m erp_ask.eval.schema_bench_joins --subsets livesqlbench_large_table --cards
"""

import argparse
import asyncio
import json
import re
import statistics
from collections import defaultdict

from erp_ask.container import build_container
from erp_ask.eval.schema_bench import DATA, BenchQuery, keys
from erp_ask.eval.schema_bench_run import DenseIndex, Strategy, load_pair, strategies
from erp_ask.indexing.join_graph import JoinEdge, JoinGraph
from erp_ask.settings import REPO_ROOT, Settings

FK = re.compile(r"FOREIGN KEY \(([^)]*)\) REFERENCES \"?(\w+)\"?\s*\(")
TERMINALS, TOP = 5, 10


def fk_graphs(subset: str) -> dict[str, JoinGraph]:
    """db -> join graph over its declared foreign keys (doc ids as table names)."""
    edges: dict[str, list[JoinEdge]] = defaultdict(list)
    for line in (DATA / subset / "corpus.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        db, _ = d["_id"].split("__", 1)
        for column, parent in FK.findall(d["text"]):
            target = f"{db}__{parent}"
            if target != d["_id"]:
                edges[db].append(JoinEdge(d["_id"], column.strip('" '), target))
    return {db: JoinGraph(e) for db, e in edges.items()}


def expand(ranked: list[str], graph: JoinGraph | None, generic: bool = False) -> list[str]:
    """Top 10 plus the tables on join paths between the top `TERMINALS`.

    app: the P3 settings unchanged (ranked tables preferred, Odoo line/link naming cheap, costly
    paths dropped). generic: plain FK distance, at most one bridge table between two terminals.
    """
    top = ranked[:TOP]
    if graph is None:
        return top
    terminals = top[:TERMINALS]
    if generic:
        found = graph.connect(terminals, max_hops=2)
    else:
        found = graph.connect(terminals, preferred=frozenset(top))
    found += [e for e in graph.edges_between(terminals) if e not in found]
    added = [t for e in found for t in (e.child, e.parent) if t not in top]
    return top + list(dict.fromkeys(added))


def recall(tables: list[str], q: BenchQuery) -> float:
    return len(set(tables) & q.gold) / len(q.gold)


async def score_label(
    run: Strategy, hybrid: Strategy, queries: list[BenchQuery], graphs: dict[str, JoinGraph]
) -> dict[str, float]:
    rows: dict[str, list[float]] = defaultdict(list)
    for q in queries:
        ranked = keys(await run(q))
        pool = ranked + [k for k in keys(await hybrid(q)) if k not in ranked]
        rows["recall@10"].append(recall(ranked[:TOP], q))
        for mode in ("app", "generic"):
            with_joins = expand(ranked, graphs.get(q.db), generic=mode == "generic")
            extra = len(with_joins) - len(ranked[:TOP])  # the LLM may keep fewer than 10
            rows[f"{mode}:recall_joins"].append(recall(with_joins, q))
            rows[f"{mode}:recall_same_size"].append(recall(pool[: TOP + extra], q))
            rows[f"{mode}:tables_added"].append(extra)
    return {k: statistics.fmean(v) for k, v in rows.items()} | {"queries": len(queries)}


async def evaluate(name: str, cards: bool, sample: int) -> dict[str, dict[str, float]]:
    container = build_container(Settings(llm_call_source="eval"))
    try:
        subset, named = load_pair(name, cards)
        dense = await asyncio.to_thread(DenseIndex, subset, container.index.embedder)
        runs = strategies(subset, named, dense, container.index.schema.rerankers)
        graphs, out = fk_graphs(name), {}
        sampled = subset.queries[:: max(1, len(subset.queries) // sample)][:sample]
        for label in ("hybrid", "hybrid+llm"):
            queries = sampled if label.startswith("hybrid+") else subset.queries
            out[label] = await score_label(runs[label], runs["hybrid"], queries, graphs)
            print(name, label, out[label], flush=True)
        return out
    finally:
        await container.aclose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="schema-bench-joins")
    parser.add_argument("--subsets", default="livesqlbench_large_table")
    parser.add_argument("--cards", action="store_true")
    parser.add_argument("--rerank-sample", type=int, default=40)
    args = parser.parse_args()
    names = args.subsets.split(",")
    results = {n: asyncio.run(evaluate(n, args.cards, args.rerank_sample)) for n in names}
    suffix = "-cards" if args.cards else ""
    path = REPO_ROOT / "eval" / "results" / f"schema-retrieval-joins{suffix}.json"
    payload = {"cards": args.cards, "terminals": TERMINALS, "results": results}
    path.write_text(json.dumps(payload, indent=1))
    print(path)


if __name__ == "__main__":
    main()
