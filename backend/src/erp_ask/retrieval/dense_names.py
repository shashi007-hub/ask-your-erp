"""Naive dense retrieval: embed table *names* only, return the top-k by cosine similarity."""

import asyncio
from uuid import UUID

from erp_ask.domain.ports import Embedder
from erp_ask.domain.schema import SchemaCatalog, ScoredTable


def readable(name: str) -> str:
    """`sale_order_line` -> `sale order line`: closer to how people phrase questions."""
    return name.replace("_", " ")


class DenseNamesRetriever:
    name = "dense_names"

    def __init__(self, catalog: SchemaCatalog, embedder: Embedder, top_k: int = 15) -> None:
        self._catalog = catalog
        self._embedder = embedder
        self._top_k = top_k
        self._vectors: list[list[float]] | None = None
        self._lock = asyncio.Lock()

    async def warm_up(self) -> None:
        """Embed all table names once (~seconds on CPU); later calls reuse the vectors."""
        async with self._lock:
            if self._vectors is None:
                names = [readable(n) for n in self._catalog.names()]
                self._vectors = await asyncio.to_thread(self._embedder.embed, names)

    def share_vectors(self, other: "DenseNamesRetriever") -> None:
        """Same catalog, different top_k: reuse the name vectors instead of embedding again."""
        self._vectors = other._vectors

    async def retrieve(self, question: str, question_id: UUID | None = None) -> list[ScoredTable]:
        await self.warm_up()
        assert self._vectors is not None
        [query] = await asyncio.to_thread(self._embedder.embed, [question])
        scored = [
            ScoredTable(table, sum(q * v for q, v in zip(query, vec, strict=True)))
            for table, vec in zip(self._catalog.tables, self._vectors, strict=True)
        ]
        scored.sort(key=lambda s: s.score, reverse=True)
        return scored[: self._top_k]
