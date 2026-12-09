"""Runs retrieval strategies over the external benchmark subsets and writes a JSON + table.

python -m erp_ask.eval.schema_bench_run [--subsets spider,bird,...] [--rerank-sample 100] [--cards]
--cards searches descriptions from erp_ask.eval.bench_cards (run that first).
"""

import argparse
import asyncio
import hashlib
import json
import statistics
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from erp_ask.container import build_container
from erp_ask.domain.cards import Card, ScoredCard
from erp_ask.domain.ports import Embedder
from erp_ask.eval.schema_bench import BenchQuery, Subset, keys, load_subset, ndcg_at, recall_at
from erp_ask.retrieval.fusion import reciprocal_rank_fusion
from erp_ask.retrieval.lexical import Bm25Index
from erp_ask.retrieval.rerankers import Reranker
from erp_ask.settings import REPO_ROOT, Settings

SUBSETS = ["spider", "bird", "beaver", "livesqlbench_table", "livesqlbench_large_table"]
POOL = 40
Strategy = Callable[[BenchQuery], Awaitable[list[ScoredCard]]]


EMBED_CACHE = REPO_ROOT / "eval" / ".cache" / "bench_embeddings"


def _cached_embed(embedder: Embedder, texts: list[str]) -> list[list[float]]:
    """Benchmark corpora are fixed: reuse vectors for the exact same texts (eval only)."""
    key = hashlib.sha256("\x1f".join(texts).encode()).hexdigest()[:24]
    path = EMBED_CACHE / f"{type(embedder).__name__}-{key}.json"
    if path.exists():
        cached: list[list[float]] = json.loads(path.read_text(encoding="utf-8"))
        return cached
    vecs = [list(v) for v in embedder.embed(texts)]
    EMBED_CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(vecs), encoding="utf-8")
    return vecs


class DenseIndex:
    """In-memory vectors per database (the benchmark has its own corpus, not our card store)."""

    def __init__(self, subset: Subset, embedder: Embedder) -> None:
        self._embedder = embedder
        self.vectors: dict[str, list[tuple[Card, list[float]]]] = {}
        for db, cards in subset.docs.items():
            vecs = _cached_embed(embedder, [c.text for c in cards])
            self.vectors[db] = list(zip(cards, vecs, strict=True))

    def search(self, q: BenchQuery, k: int) -> list[ScoredCard]:
        [probe] = self._embedder.embed([q.text])
        scored = [ScoredCard(c, sum(a * b for a, b in zip(v, probe, strict=True)))
                  for c, v in self.vectors[q.db]]  # fmt: skip
        return sorted(scored, key=lambda s: -s.score)[:k]


def strategies(
    subset: Subset, named: Subset, dense: DenseIndex, rerankers: dict[str, Reranker]
) -> dict[str, Strategy]:
    bm25 = {db: Bm25Index(cards) for db, cards in subset.docs.items()}
    bm25_named = {db: Bm25Index(cards) for db, cards in named.docs.items()}

    async def lexical(q: BenchQuery) -> list[ScoredCard]:
        return bm25[q.db].search(q.text, POOL)

    async def lexical_named(q: BenchQuery) -> list[ScoredCard]:
        return bm25_named[q.db].search(q.text, POOL)

    async def dense_only(q: BenchQuery) -> list[ScoredCard]:
        return await asyncio.to_thread(dense.search, q, POOL)

    async def hybrid(q: BenchQuery) -> list[ScoredCard]:
        return reciprocal_rank_fusion([await dense_only(q), await lexical(q)], POOL)

    def reranked(kind: str) -> Strategy:
        async def run(q: BenchQuery) -> list[ScoredCard]:
            return await rerankers[kind].rerank(q.text, await hybrid(q), 10, None)

        return run

    return {"bm25": lexical, "bm25+names": lexical_named, "dense": dense_only, "hybrid": hybrid,
            "hybrid+bge": reranked("bge"), "hybrid+llm": reranked("llm")}  # fmt: skip


async def score(strategy: Strategy, queries: list[BenchQuery]) -> dict[str, float]:
    recalls, ndcgs, started = [], [], time.perf_counter()
    for q in queries:
        ranked = keys(await strategy(q))
        recalls.append(recall_at(ranked, q.gold))
        ndcgs.append(ndcg_at(ranked, q.gold))
    ms = (time.perf_counter() - started) * 1000 / max(1, len(queries))
    return {"recall@10": statistics.fmean(recalls), "ndcg@10": statistics.fmean(ndcgs),
            "queries": len(queries), "ms_per_query": round(ms, 1)}  # fmt: skip


CARDS = REPO_ROOT / "eval" / "data" / "external" / "generated-cards"


def load_pair(name: str, cards: bool) -> tuple[Subset, Subset]:
    """(searched docs, docs with names). With generated cards both are the cards (names inside)."""
    if not cards:
        return load_subset(name), load_subset(name, with_names=True)
    generated = json.loads((CARDS / f"{name}.json").read_text(encoding="utf-8"))
    carded = load_subset(name, cards=generated)
    return carded, carded


async def main(subsets: list[str], sample: int, cards: bool) -> None:
    container = build_container(Settings(llm_call_source="eval"))
    out: dict[str, dict[str, dict[str, float]]] = {}
    try:
        embedder, rerankers = container.index.embedder, container.index.schema.rerankers
        for name in subsets:
            subset, named = load_pair(name, cards)
            dense = await asyncio.to_thread(DenseIndex, subset, embedder)
            runs = strategies(subset, named, dense, rerankers)
            if cards:
                runs.pop("bm25+names")  # names are already in every card
            sampled = subset.queries[:: max(1, len(subset.queries) // sample)][:sample]
            out[name] = {}
            for label, strategy in runs.items():
                queries = sampled if label.startswith("hybrid+") else subset.queries
                out[name][label] = await score(strategy, queries)
                print(name, ("cards:" if cards else "") + label, out[name][label], flush=True)
    finally:
        await container.aclose()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    kind = "schema-retrieval-cards" if cards else "schema-retrieval"
    path = REPO_ROOT / "eval" / "results" / f"{kind}__{stamp}.json"
    payload = {"created_at": stamp, "rerank_sample": sample, "cards": cards, "results": out}
    path.write_text(json.dumps(payload, indent=1))
    print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="schema-bench")
    parser.add_argument("--subsets", default=",".join(SUBSETS))
    parser.add_argument("--rerank-sample", type=int, default=100)
    parser.add_argument("--cards", action="store_true", help="search generated table cards")
    args = parser.parse_args()
    asyncio.run(main(args.subsets.split(","), args.rerank_sample, args.cards))
