"""Dense search over schema cards: embed the question, nearest cards in pgvector."""

import asyncio
from typing import Protocol

from erp_ask.domain.cards import ScoredCard
from erp_ask.domain.ports import Embedder


class DenseCardStore(Protocol):
    async def search_dense(
        self, vector: list[float], k: int, kind: str = "table"
    ) -> list[ScoredCard]: ...


class DenseCardSearch:
    def __init__(self, store: DenseCardStore, embedder: Embedder) -> None:
        self._store = store
        self._embedder = embedder

    async def search(self, question: str, k: int) -> list[ScoredCard]:
        [vector] = await asyncio.to_thread(self._embedder.embed, [question])
        return await self._store.search_dense(vector, k)
