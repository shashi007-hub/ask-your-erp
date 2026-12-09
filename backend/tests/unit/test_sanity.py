from decimal import Decimal

from erp_ask.domain.results import ResultSet
from erp_ask.sql.sanity import check


def result(columns: tuple[str, ...], rows: list[tuple[object, ...]]) -> ResultSet:
    return ResultSet(columns, tuple(rows), truncated=False, elapsed_ms=1)


def test_a_normal_result_is_fine() -> None:
    assert not check(result(("name", "total"), [("a", 10), ("b", Decimal("2.5"))])).suspicious


def test_flags_empty_duplicates_nulls_and_huge_numbers() -> None:
    assert "no rows" in check(result(("x",), [])).as_hint()
    assert "duplicates" in check(result(("x",), [("a",), ("a",), ("a",), ("b",)])).as_hint()
    nulls = check(result(("x", "y"), [(1, None), (2, None)]))
    assert "'y' is always NULL" in nulls.as_hint()
    assert "large" in check(result(("total",), [(Decimal("5e13"),)])).as_hint()
