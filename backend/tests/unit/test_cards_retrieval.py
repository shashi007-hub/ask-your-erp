"""Card text + hash, BM25 and reciprocal rank fusion (deterministic retrieval pieces)."""

import dataclasses

from erp_ask.domain.cards import Card, ScoredCard
from erp_ask.domain.schema import SchemaColumn, SchemaTable
from erp_ask.indexing.card_builder import card_text, prompt_text, schema_hash
from erp_ask.retrieval.fusion import reciprocal_rank_fusion
from erp_ask.retrieval.lexical import Bm25Index

ORDER = SchemaTable(
    "sale_order",
    (
        SchemaColumn("id", "integer"),
        SchemaColumn("write_uid", "integer", "res_users"),
        SchemaColumn("partner_id", "integer", "res_partner", "Customer"),
        SchemaColumn("state", "character varying", None, "Status", ("draft", "sale")),
        SchemaColumn("amount_total", "numeric", None, "Total"),
    ),
    label="Sales Order",
    row_estimate=24,
)


def card(key: str, text: str) -> Card:
    return Card("table", key, text, "", "none", "h")


def test_card_leads_with_meaning_and_skips_bookkeeping_columns() -> None:
    text = card_text(ORDER, "One confirmed or quoted sale to a customer.")
    assert text.startswith("TABLE sale_order — Sales Order\nOne confirmed or quoted sale")
    assert "partner_id (Customer, -> res_partner)" in text
    assert "state (Status, draft|sale)" in text
    assert "Columns: partner_id" in text
    assert "write_uid" not in text and "res_users" not in text
    assert "[draft|sale]" in prompt_text(ORDER, "x")


def test_schema_hash_ignores_data_but_not_structure() -> None:
    sampled_differently = dataclasses.replace(ORDER, row_estimate=99)
    assert schema_hash(sampled_differently) == schema_hash(ORDER)
    renamed = dataclasses.replace(ORDER, columns=ORDER.columns[:-1])
    assert schema_hash(renamed) != schema_hash(ORDER)


def test_bm25_prefers_rare_matching_terms_and_handles_plurals() -> None:
    index = Bm25Index([
        card("sale_order", "TABLE sale_order — Sales Order. customer order quotation"),
        card("stock_quant", "TABLE stock_quant — Quants. stock on hand quantity location"),
        card("res_partner", "TABLE res_partner — Contact. customer vendor"),
    ])  # fmt: skip
    assert [s.card.key for s in index.search("How many quotations are open?", 3)] == ["sale_order"]
    assert index.search("stock on hand per location", 1)[0].card.key == "stock_quant"
    assert index.search("weather tomorrow", 3) == []


def test_rrf_rewards_agreement_between_rankings() -> None:
    a, b, c = card("a", ""), card("b", ""), card("c", "")
    dense = [ScoredCard(a, 0.9), ScoredCard(b, 0.8), ScoredCard(c, 0.1)]
    lexical = [ScoredCard(b, 12.0), ScoredCard(c, 3.0)]
    fused = reciprocal_rank_fusion([dense, lexical], k=2)
    assert [s.card.key for s in fused] == ["b", "c"]
