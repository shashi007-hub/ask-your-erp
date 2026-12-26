"""LiveSQLBench scoring (the official read-only check), field parsing and knowledge-base rules."""

from datetime import datetime
from decimal import Decimal

from erp_ask.eval.livesqlbench.kb import rule_text
from erp_ask.eval.livesqlbench.scoring import clean_sql, official_match
from erp_ask.eval.livesqlbench.suite import as_list, gold_tables


def test_clean_sql_drops_comments_distinct_and_round_but_keeps_distinct_on() -> None:
    sql = "SELECT DISTINCT ROUND(AVG(x), 2) -- note\nFROM t /* c */ WHERE y = ROUND(z)"
    assert clean_sql(sql) == "SELECT AVG(x) FROM t WHERE y = z"
    assert "DISTINCT ON" in clean_sql("SELECT DISTINCT ON (a) a FROM t")
    assert clean_sql("SELECT round(round(a, 1) * 2, 3) FROM t") == "SELECT a * 2 FROM t"


def test_rows_compare_as_sets_unless_order_matters() -> None:
    gold = [("a", 1), ("b", 2)]
    assert official_match(gold, [("b", 2), ("a", 1), ("a", 1)], order=False)
    assert not official_match(gold, [("b", 2), ("a", 1)], order=True)
    assert not official_match(gold, [("a", 1, "extra"), ("b", 2, "extra")], order=False)


def test_numbers_round_to_two_places_and_dates_drop_time() -> None:
    assert official_match([(Decimal("1.005"),)], [(1.0049999,)], order=False) is False
    assert official_match([(Decimal("1.234"),)], [(1.2301,)], order=False)
    assert official_match([("2024-05-01",)], [(datetime(2024, 5, 1, 13, 5),)], order=False)


def test_empty_result_on_either_side_is_a_fail() -> None:
    assert not official_match([], [], order=False)
    assert not official_match([(1,)], [], order=False)


def test_fields_parse_from_json_python_literals_and_plain_strings() -> None:
    assert as_list("{'order': True, 'decimal': 2}") == [{"order": True, "decimal": 2}]
    assert as_list('["SELECT 1", "SELECT 2"]') == ["SELECT 1", "SELECT 2"]
    assert as_list("SELECT 1") == ["SELECT 1"]
    assert as_list("[]") == []


def test_gold_tables_skip_ctes() -> None:
    assert gold_tables(("WITH c AS (SELECT * FROM a) SELECT * FROM c JOIN b ON true",)) == (
        "a",
        "b",
    )


def test_knowledge_rule_carries_the_entries_it_is_built_on() -> None:
    kb = {
        0: {"id": 0, "knowledge": "Yield", "description": "Output per kW.", "definition": "E / P",
            "children_knowledge": -1},
        1: {"id": 1, "knowledge": "Top plant", "description": "Best plant.",
            "definition": "Highest Yield", "children_knowledge": [0]},
    }  # fmt: skip
    text = rule_text(kb, 1)
    assert text.startswith("Top plant: Best plant. Definition: Highest Yield")
    assert "Uses: Yield = E / P" in text
    assert "Uses" not in rule_text(kb, 0)
