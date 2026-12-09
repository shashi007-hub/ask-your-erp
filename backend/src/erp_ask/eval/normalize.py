"""Execution-accuracy comparison (docs/07-evaluation.md).

Rule: cells are normalised (numbers rounded to 4 dp, dates to ISO, Odoo jsonb names to their
English text, strings trimmed); every gold column must match a distinct predicted column (extra
predicted columns are allowed); then the projected predicted rows must equal the gold rows as a
multiset, or as a sequence when the question asks for an order ("top 5", "per month ... ordered").
"""

from collections import Counter
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal

Cell = object
Rows = Sequence[Sequence[Cell]]


def normalize_cell(value: Cell) -> Cell:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float | Decimal):
        return round(float(value), 4) + 0.0  # + 0.0 turns -0.0 into 0.0
    if isinstance(value, datetime):
        return (
            value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat()
        )
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        english = value.get("en_US")
        return english.strip() if isinstance(english, str) else repr(sorted(value.items()))
    return str(value).strip()


def results_match(gold: Rows, pred: Rows, ordered: bool) -> bool:
    if len(gold) != len(pred):
        return False
    if not gold:
        return True
    g_rows = [[normalize_cell(c) for c in row] for row in gold]
    p_rows = [[normalize_cell(c) for c in row] for row in pred]
    mapping = _match_columns(g_rows, p_rows, ordered)
    if mapping is None:
        return False
    projected = [tuple(row[j] for j in mapping) for row in p_rows]
    expected = [tuple(row) for row in g_rows]
    if ordered:
        return projected == expected
    return Counter(map(repr, projected)) == Counter(map(repr, expected))


def _match_columns(
    gold: list[list[Cell]], pred: list[list[Cell]], ordered: bool
) -> list[int] | None:
    """For each gold column, the index of a distinct predicted column with the same values."""

    def column(rows: list[list[Cell]], i: int) -> object:
        values = [row[i] for row in rows]
        return values if ordered else sorted(map(repr, values))

    used: set[int] = set()
    mapping: list[int] = []
    for g in range(len(gold[0])):
        target = column(gold, g)
        match = next(
            (p for p in range(len(pred[0])) if p not in used and column(pred, p) == target), None
        )
        if match is None:
            return None
        used.add(match)
        mapping.append(match)
    return mapping
