"""The ERP schema loaded once, the stored cards, and the retrievers built from them.

Questions wait for `ready` (catalog + loaded embedding model). Card-based strategies also need
cards in the app DB (`make index`); until then they answer 409 with a clear message.
"""

import asyncio
from dataclasses import dataclass

import structlog
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.cards import Card, ScoredCard
from erp_ask.domain.errors import IndexNotReadyError
from erp_ask.domain.ports import Embedder
from erp_ask.domain.schema import SchemaCatalog, ScoredTable
from erp_ask.indexing.card_builder import prompt_text
from erp_ask.indexing.indexer import load_sampled_catalog
from erp_ask.indexing.join_graph import JoinGraph
from erp_ask.indexing.sampler import SamplePolicy
from erp_ask.persistence.repositories.cards import PgVectorCardStore
from erp_ask.pipeline.config import CARD_RETRIEVALS, PipelineConfig
from erp_ask.retrieval.base import SchemaRetriever
from erp_ask.retrieval.card_retriever import CardRetriever, Search
from erp_ask.retrieval.dense import DenseCardSearch
from erp_ask.retrieval.dense_names import DenseNamesRetriever
from erp_ask.retrieval.full_schema import FullSchemaRetriever
from erp_ask.retrieval.fusion import reciprocal_rank_fusion
from erp_ask.retrieval.lexical import Bm25Index
from erp_ask.retrieval.rerankers import Reranker

log = structlog.get_logger()
WARM_TOP_K = 15


@dataclass(frozen=True)
class SchemaIndexDeps:
    erp_db: AsyncEngine
    embedder: Embedder
    store: PgVectorCardStore
    samples: SamplePolicy
    rerankers: dict[str, Reranker]  # "bge" | "llm"
    warm_names: bool = False  # embed all table names at startup (minutes on a small server)


class SchemaIndex:
    def __init__(self, deps: SchemaIndexDeps) -> None:
        self._d = deps
        self.catalog: SchemaCatalog | None = None
        self.cards: dict[str, Card] = {}
        self.graph = JoinGraph([])
        self._bm25: Bm25Index | None = None
        self._kind_bm25: dict[str, Bm25Index] = {}
        self._dense = DenseCardSearch(deps.store, deps.embedder)
        self._names: dict[int, DenseNamesRetriever] = {}
        self.ready = False
        self.error: str | None = None

    @property
    def rerankers(self) -> dict[str, Reranker]:
        return self._d.rerankers

    async def build(self) -> None:
        """Introspect the ERP, load the model and cards. Runs in the background at startup."""
        try:
            self.catalog = await load_sampled_catalog(self._d.erp_db, self._d.samples)
            self.graph = JoinGraph.from_catalog(self.catalog)
            if self._d.warm_names:
                await self._names_for(WARM_TOP_K).warm_up()
            else:  # load the model now, not during the first question
                await asyncio.to_thread(self._d.embedder.embed, ["warm up"])
            await self._load_cards_or_degrade()
            self.ready = True
            log.info("schema_index_ready", tables=len(self.catalog.tables), cards=len(self.cards))
        except Exception as exc:  # keep the app up; health and 409s explain it
            self.error = type(exc).__name__
            log.exception("schema_index_failed")

    async def _load_cards_or_degrade(self) -> None:
        """Name-based pipelines work without cards; card pipelines answer 409 until a rebuild."""
        try:
            await self.reload_cards()
        except Exception:  # app DB / card store unreachable
            log.warning("schema_cards_unavailable", exc_info=True)

    async def reload_cards(self) -> None:
        self.cards = {card.key: card for card in await self._d.store.all()}
        self._bm25 = Bm25Index(list(self.cards.values())) if self.cards else None
        for kind in ("glossary", "example"):
            self._kind_bm25[kind] = Bm25Index(await self._d.store.all(kind))

    def bridge_for(self, name: str) -> ScoredTable | None:
        """How a table added by joins or rules is shown to the SQL writer."""
        table = self.catalog.get(name) if self.catalog else None
        if table is None:
            return None
        card = self.cards.get(name)
        return ScoredTable(
            table, 0.0, "bridge", prompt_text(table, card.description if card else "")
        )

    async def search_cards(self, question: str, kind: str, k: int) -> list[Card]:
        """Hybrid search over rule or example cards."""
        bm25 = self._kind_bm25.get(kind)
        if bm25 is None:
            return []
        [vector] = await asyncio.to_thread(self._d.embedder.embed, [question])
        dense = await self._d.store.search_dense(vector, k * 3, kind)
        fused = reciprocal_rank_fusion([dense, bm25.search(question, k * 3)], k)
        return [s.card for s in fused]

    def retriever(self, config: PipelineConfig) -> SchemaRetriever:
        if not self.ready or self.catalog is None:
            raise IndexNotReadyError("The schema index is still being built. Try again shortly.")
        if config.retrieval == "full_schema":
            return FullSchemaRetriever(self.catalog)
        if config.retrieval == "dense_names":
            return self._names_for(config.top_k)
        assert config.retrieval in CARD_RETRIEVALS
        return self._card_retriever(config)

    def _card_retriever(self, config: PipelineConfig) -> CardRetriever:
        if self._bm25 is None or self.catalog is None:
            raise IndexNotReadyError("No schema cards yet: run `make index` (or rebuild in admin).")
        searches: list[Search] = []
        if config.retrieval in ("dense_cards", "hybrid"):
            searches.append(self._dense.search)
        if config.retrieval in ("lexical", "hybrid"):
            bm25 = self._bm25

            async def lexical(question: str, k: int) -> list[ScoredCard]:
                return bm25.search(question, k)

            searches.append(lexical)
        reranker = None if config.reranker == "none" else self._d.rerankers[config.reranker]
        return CardRetriever(
            config.retrieval, searches, self.catalog, self.cards, config.top_k,
            config.candidates, reranker,
        )  # fmt: skip

    def _names_for(self, top_k: int) -> DenseNamesRetriever:
        assert self.catalog is not None
        if top_k not in self._names:
            shared = next(iter(self._names.values()), None)
            retriever = DenseNamesRetriever(self.catalog, self._d.embedder, top_k)
            if shared is not None:
                retriever.share_vectors(shared)
            self._names[top_k] = retriever
        return self._names[top_k]

    def start(self) -> None:
        """Build in the background (startup must not wait for the model download)."""
        self._task = asyncio.create_task(self.build(), name="schema-index")

    async def stop(self) -> None:
        task = getattr(self, "_task", None)
        if task is not None and not task.done():
            task.cancel()
