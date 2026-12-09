"""Retrieval regression (P2 gate): hybrid recall@10 on the answerable own-erp questions.

Dense rankings are frozen in the fixture (bge-m3 does not run in CI); BM25 and fusion run live, so
a change to card text, tokenisation or fusion that hurts recall fails here. Refresh the fixture
with `python -m erp_ask.eval.freeze` after re-indexing on purpose.
"""

import json
from pathlib import Path

import pytest

from erp_ask.domain.cards import Card, ScoredCard
from erp_ask.retrieval.fusion import reciprocal_rank_fusion
from erp_ask.retrieval.lexical import Bm25Index

FIXTURE = Path(__file__).parents[1] / "fixtures" / "retrieval_frozen.json"


@pytest.mark.skipif(not FIXTURE.exists(), reason="run `python -m erp_ask.eval.freeze` first")
def test_hybrid_recall_at_10_does_not_regress() -> None:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cards = {c["key"]: Card("table", c["key"], c["text"], "", "none", "") for c in data["cards"]}
    bm25 = Bm25Index(list(cards.values()))
    recalls = []
    for q in data["questions"]:
        dense = [ScoredCard(cards[k], 1.0) for k in q["dense"] if k in cards]
        fused = reciprocal_rank_fusion([dense, bm25.search(q["question"], 40)], 40)
        top = {s.card.key for s in fused[:10]}
        gold = set(q["gold_tables"])
        recalls.append(len(top & gold) / len(gold))

    recall = sum(recalls) / len(recalls)
    assert len(recalls) == len(data["questions"]) >= 40
    assert recall >= data["floor"], f"hybrid recall@10 fell to {recall:.3f}"
