"""PgVectorCardStore: schema cards in the app DB; dense search runs in Postgres (pgvector)."""

import hashlib
from collections.abc import Sequence

from sqlalchemy import Float, bindparam, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.cards import Card, CardRow, CardSummary, IndexStatus, ScoredCard
from erp_ask.persistence.card_tables import EMBEDDING_DIM, schema_cards
from erp_ask.persistence.vector_type import Vector

c = schema_cards.c
CARD_COLUMNS = (c.kind, c.key, c.text, c.description, c.source, c.schema_hash)


def _card(row: Sequence[object]) -> Card:
    kind, key, text, description, source, schema_hash = row[:6]
    return Card(kind, str(key), str(text), str(description), source, str(schema_hash))  # type: ignore[arg-type]


class PgVectorCardStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def all(self, kind: str = "table") -> list[Card]:
        query = select(*CARD_COLUMNS).where(c.kind == kind).order_by(c.key)
        async with self._engine.connect() as conn:
            return [_card(r) for r in (await conn.execute(query)).all()]

    async def upsert(self, rows: Sequence[CardRow]) -> None:
        if not rows:
            return
        values = [
            {
                "kind": r.card.kind, "key": r.card.key, "text": r.card.text,
                "description": r.card.description, "source": r.card.source,
                "schema_hash": r.card.schema_hash, "embedding": r.embedding, "label": r.label,
                "column_count": r.column_count, "row_estimate": r.row_estimate,
            }
            for r in rows
        ]  # fmt: skip
        stmt = insert(schema_cards)
        updates = {k: stmt.excluded[k] for k in values[0] if k not in ("kind", "key")}
        stmt = stmt.on_conflict_do_update(
            index_elements=["kind", "key"], set_={**updates, "built_at": func.now()}
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt, values)

    async def delete_except(self, kind: str, keep: set[str]) -> int:
        query = delete(schema_cards).where(c.kind == kind, c.key.not_in(keep))
        async with self._engine.begin() as conn:
            return (await conn.execute(query)).rowcount

    async def search_dense(
        self, vector: list[float], k: int, kind: str = "table"
    ) -> list[ScoredCard]:
        """Cosine similarity (vectors are normalised): 1 - cosine distance."""
        probe = bindparam("probe", vector, type_=Vector(EMBEDDING_DIM))
        distance = c.embedding.op("<=>", return_type=Float)(probe)
        query = (
            select(*CARD_COLUMNS, (1 - distance).label("score"))
            .where(c.kind == kind)
            .order_by(distance)
            .limit(k)
        )
        async with self._engine.connect() as conn:
            rows = (await conn.execute(query)).all()
        return [ScoredCard(_card(r), float(r.score)) for r in rows]

    async def summaries(self, q: str | None, limit: int, after: str | None) -> list[CardSummary]:
        query = select(c.key, c.label, c.description, c.column_count, c.row_estimate).where(
            c.kind == "table"
        )
        if q:
            like = f"%{q}%"
            query = query.where(
                or_(c.key.ilike(like), c.label.ilike(like), c.description.ilike(like))
            )
        if after:
            query = query.where(c.key > after)
        async with self._engine.connect() as conn:
            rows = (await conn.execute(query.order_by(c.key).limit(limit))).all()
        return [
            CardSummary(r.key, r.label, r.description, r.column_count, r.row_estimate) for r in rows
        ]

    async def status(self) -> IndexStatus:
        query = select(c.key, c.schema_hash, c.built_at).where(c.kind == "table").order_by(c.key)
        async with self._engine.connect() as conn:
            rows = (await conn.execute(query)).all()
        if not rows:
            return IndexStatus(False, "", 0, None)
        digest = hashlib.sha256("".join(r.schema_hash for r in rows).encode()).hexdigest()[:16]
        built = max(r.built_at for r in rows).isoformat()
        return IndexStatus(True, digest, len(rows), built)
