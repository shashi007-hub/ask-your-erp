"""Bounds the size of a result: a row cap alone still lets a few huge cells fill memory and disk."""

from collections.abc import Sequence

MAX_CELL_CHARS = 10_000
MAX_RESULT_CHARS = 2_000_000


def fit_rows(rows: Sequence[Sequence[object]]) -> tuple[list[tuple[object, ...]], bool]:
    """Shorten very long text cells and stop at the total cap. Returns (rows, whether cut)."""
    kept: list[tuple[object, ...]] = []
    used = 0
    for row in rows:
        fitted = tuple(_fit_cell(cell) for cell in row)
        used += sum(len(c) if isinstance(c, str) else len(str(c)) for c in fitted)
        if used > MAX_RESULT_CHARS:
            return kept, True
        kept.append(fitted)
    return kept, False


def _fit_cell(cell: object) -> object:
    if isinstance(cell, str) and len(cell) > MAX_CELL_CHARS:
        return cell[:MAX_CELL_CHARS] + "…"
    return cell
