"""Freezes retrieval inputs for the CI regression test (no model or database needed in CI).

  python -m erp_ask.eval.freeze   ->  backend/tests/fixtures/retrieval_frozen.json

Stores every card's text and, per answerable own-erp question, the dense (bge-m3) top-k card keys.
The test recomputes BM25 + fusion from these and checks recall@10 against the frozen floor.
"""

import asyncio
import json
import sys
from pathlib import Path

from erp_ask.container import build_container
from erp_ask.eval.suite import load_suite
from erp_ask.retrieval.dense import DenseCardSearch
from erp_ask.retrieval.fusion import reciprocal_rank_fusion
from erp_ask.retrieval.lexical import Bm25Index
from erp_ask.settings import REPO_ROOT, Settings

OUT = REPO_ROOT / "backend" / "tests" / "fixtures" / "retrieval_frozen.json"
CANDIDATES = 40
SLACK = 0.02  # the test fails only if recall@10 drops more than this below today's value


async def main() -> None:
    container = build_container(Settings(llm_call_source="eval"))
    try:
        cards = await container.index.store.all()
        dense = DenseCardSearch(container.index.store, container.index.embedder)
        bm25 = Bm25Index(cards)
        questions = []
        recalls = []
        for q in load_suite("own-erp"):
            if not q.answerable:
                continue
            ranked = [s.card.key for s in await dense.search(q.question, CANDIDATES)]
            questions.append({"id": q.id, "question": q.question, "gold_tables": q.gold_tables,
                              "dense": ranked})  # fmt: skip
            fused = reciprocal_rank_fusion(
                [await dense.search(q.question, CANDIDATES), bm25.search(q.question, CANDIDATES)],
                CANDIDATES,
            )
            top = {s.card.key for s in fused[:10]}
            recalls.append(len(top & set(q.gold_tables)) / len(set(q.gold_tables)))
        recall = sum(recalls) / len(recalls)
        payload = {
            "recall_at_10": round(recall, 4),
            "floor": round(recall - SLACK, 4),
            "cards": [{"key": c.key, "text": c.text} for c in cards],
            "questions": questions,
        }
        out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT  # container: write via /app/eval
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"hybrid recall@10 = {recall:.3f} over {len(questions)} questions -> {out}")
    finally:
        await container.aclose()


if __name__ == "__main__":
    asyncio.run(main())
