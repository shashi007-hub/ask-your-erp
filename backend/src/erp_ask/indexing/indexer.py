"""Builds schema cards: introspect -> sample -> describe (missing only) -> embed (changed only).

Re-indexing skips work: a table whose schema hash is unchanged keeps its description (no LLM call),
and a card whose text is unchanged keeps its vector (no embedding).
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.cards import Card, CardRow
from erp_ask.domain.ports import Embedder
from erp_ask.domain.schema import SchemaCatalog, SchemaTable
from erp_ask.indexing.card_builder import card_text, schema_hash
from erp_ask.indexing.describer import Describer
from erp_ask.indexing.field_help import load_field_help
from erp_ask.indexing.glossary import Glossary
from erp_ask.indexing.introspect import load_catalog
from erp_ask.indexing.json_keys import sample_json_keys
from erp_ask.indexing.sampler import SamplePolicy, sample_values
from erp_ask.persistence.repositories.cards import PgVectorCardStore

log = structlog.get_logger()
EMBED_BATCH = 32


@dataclass
class IndexReport:
    tables: int = 0
    described: int = 0
    embedded: int = 0
    unchanged: int = 0
    removed: int = 0
    progress: float = 0.0  # 0..1
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class IndexerDeps:
    erp_db: AsyncEngine
    store: PgVectorCardStore
    embedder: Embedder
    describer: Describer
    samples: SamplePolicy
    overrides: dict[str, str]
    glossary: Glossary


async def load_sampled_catalog(erp_db: AsyncEngine, policy: SamplePolicy) -> SchemaCatalog:
    bare = await load_catalog(erp_db)
    samples = await sample_values(erp_db, bare, policy)
    keys = await sample_json_keys(erp_db, bare, policy.json)
    return await load_catalog(erp_db, samples, await load_field_help(erp_db), keys)


class Indexer:
    def __init__(self, deps: IndexerDeps) -> None:
        self._d = deps

    async def run(
        self, job_id: UUID, describe_missing: bool, on_progress: Callable[[IndexReport], None]
    ) -> IndexReport:
        report = IndexReport()
        catalog = await load_sampled_catalog(self._d.erp_db, self._d.samples)
        existing = {card.key: card for card in await self._d.store.all()}
        report.tables = len(catalog.tables)
        descriptions = self._reuse(catalog, existing)
        todo = [t for t in catalog.tables if t.name not in descriptions]
        if describe_missing and todo:
            done = 0

            def advance(n: int) -> None:
                nonlocal done
                done += n
                report.progress = 0.8 * done / len(todo)
                on_progress(report)

            llm = await self._d.describer.describe(todo, job_id, advance)
            descriptions.update({k: (v, "llm") for k, v in llm.items()})
            report.described = len(llm)
        cards = [self._card(t, descriptions) for t in catalog.tables]
        await self._store(catalog, cards, existing, report)
        report.removed = await self._d.store.delete_except("table", {c.key for c in cards})
        for kind, extra in (
            ("glossary", self._d.glossary.rules),
            ("example", self._d.glossary.examples),
        ):
            old = {card.key: card for card in await self._d.store.all(kind)}
            await self._store(catalog, extra, old, IndexReport())
            await self._d.store.delete_except(kind, {c.key for c in extra})
        report.progress = 1.0
        on_progress(report)
        log.info("index_built", **{k: v for k, v in vars(report).items() if k != "notes"})
        return report

    def _reuse(
        self, catalog: SchemaCatalog, existing: dict[str, Card]
    ) -> dict[str, tuple[str, str]]:
        """Overrides always; otherwise an LLM description whose schema hash still matches."""
        keep: dict[str, tuple[str, str]] = {}
        for table in catalog.tables:
            old = existing.get(table.name)
            if table.name in self._d.overrides:
                keep[table.name] = (self._d.overrides[table.name], "override")
            elif old and old.source == "llm" and old.schema_hash == schema_hash(table):
                keep[table.name] = (old.description, "llm")
        return keep

    def _card(self, table: SchemaTable, descriptions: dict[str, tuple[str, str]]) -> Card:
        description, source = descriptions.get(table.name, (table.label or "", "comment"))
        if not description:
            source = "none"
        text = card_text(table, description)
        return Card("table", table.name, text, description, source, schema_hash(table))  # type: ignore[arg-type]

    async def _store(
        self,
        catalog: SchemaCatalog,
        cards: list[Card],
        existing: dict[str, Card],
        report: IndexReport,
    ) -> None:
        changed = [c for c in cards if (old := existing.get(c.key)) is None or old != c]
        report.unchanged = len(cards) - len(changed)
        for i in range(0, len(changed), EMBED_BATCH):
            batch = changed[i : i + EMBED_BATCH]
            vectors = await asyncio.to_thread(self._d.embedder.embed, [c.text for c in batch])
            rows = []
            for card, vector in zip(batch, vectors, strict=True):
                table = catalog.get(card.key) if card.kind == "table" else None
                if table is None:  # rule or example card
                    rows.append(CardRow(card, vector, None, 0, -1))
                else:
                    rows.append(
                        CardRow(card, vector, table.label, len(table.columns), table.row_estimate)
                    )
            await self._d.store.upsert(rows)
            report.embedded += len(batch)
