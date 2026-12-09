from datetime import date
from decimal import Decimal

from erp_ask.eval.normalize import results_match


def test_matches_on_gold_columns_ignoring_extra_columns_order_and_rounding() -> None:
    gold = [("Acme", Decimal("10.00001")), ("Gemini", Decimal("5"))]
    pred = [(5.0, "Gemini", 2), (10.0, {"en_US": "Acme"}, 1)]  # extra column, swapped order
    assert results_match(gold, pred, ordered=False)


def test_order_wrong_values_and_row_counts() -> None:
    gold = [("a", 2), ("b", 1)]
    assert not results_match(gold, [("b", 1), ("a", 2)], ordered=True)
    assert not results_match(gold, [("a", 2), ("b", 3)], ordered=False)
    assert not results_match(gold, [("a", 2)], ordered=False)
    assert results_match([(date(2026, 10, 1),)], [("2026-10-01",)], ordered=False)
