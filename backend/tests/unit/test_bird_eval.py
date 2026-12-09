"""BIRD Mini-Dev scoring: strict (official) vs lenient comparison, gold tables, hint text."""

from erp_ask.eval.bird.scoring import lenient_match, strict_match
from erp_ask.eval.bird.suite import BirdQuestion, gold_tables


def test_strict_ignores_row_order_and_duplicates_like_bird() -> None:
    gold = [("a", 1), ("b", 2)]
    assert strict_match(gold, [("b", 2), ("a", 1), ("a", 1)])


def test_strict_rejects_extra_column_but_lenient_accepts_it() -> None:
    gold = [("a",), ("b",)]
    pred = [("a", 10), ("b", 20)]
    assert not strict_match(gold, pred)
    assert lenient_match(gold, pred)


def test_floats_compare_after_rounding() -> None:
    assert strict_match([(0.3,)], [(0.30000001,)])


def test_gold_tables_skip_ctes() -> None:
    sql = "WITH c AS (SELECT * FROM frpm) SELECT * FROM c JOIN schools s ON s.cdscode = c.cdscode"
    assert gold_tables(sql) == ("frpm", "schools")


def test_hint_is_appended_only_when_asked_and_present() -> None:
    q = BirdQuestion(1, "db", "How many?", "x = y", "SELECT 1", "simple", ())
    assert q.ask(False) == "How many?"
    assert q.ask(True) == "How many?\nHint: x = y"
    assert BirdQuestion(2, "db", "How many?", " ", "SELECT 1", "simple", ()).ask(True) == "How many?"
