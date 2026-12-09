"""PgVectorCardStore against the compose app-db (pgvector)."""

import math

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.cards import Card, CardRow
from erp_ask.persistence.repositories.cards import PgVectorCardStore

pytestmark = pytest.mark.integration


def unit(i: int) -> list[float]:
    v = [0.0] * 1024
    v[i] = 1.0
    return v


def row(key: str, axis: int, description: str = "") -> CardRow:
    card = Card("table", key, f"TABLE {key}", description, "llm", f"h-{key}")
    return CardRow(card, unit(axis), key.title(), 3, 10)


async def test_round_trip_dense_search_and_cleanup(app_test_db: AsyncEngine) -> None:
    store = PgVectorCardStore(app_test_db)
    await store.upsert([row("sale_order", 0), row("stock_quant", 1), row("res_partner", 2)])
    await store.upsert([row("sale_order", 0, "updated")])  # upsert, not duplicate

    probe = [0.0] * 1024
    probe[1], probe[0] = 0.8, 0.6
    hits = await store.search_dense(probe, k=2)
    assert [h.card.key for h in hits] == ["stock_quant", "sale_order"]
    assert math.isclose(hits[0].score, 0.8, abs_tol=1e-4)

    assert (await store.summaries("updated", 10, None))[0].key == "sale_order"
    assert await store.delete_except("table", {"sale_order"}) == 2
    status = await store.status()
    assert status.indexed and status.card_count == 1
