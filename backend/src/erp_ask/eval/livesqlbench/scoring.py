"""LiveSQLBench's official check for read-only tasks (bird-bench/livesqlbench,
evaluation/src/test_utils.py, `ex_base`), reimplemented:

- both SQL texts lose comments, DISTINCT (not DISTINCT ON) and ROUND(x, n) -> x before they run;
- numbers are rounded to 2 places (half up), dates become YYYY-MM-DD, JSON values sorted text;
- rows compare as sets, or as lists when the task's `order` flag is set; column names are ignored,
  column order is not; an empty result on either side is a fail.
"""

import json
import re
from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

Rows = Sequence[Sequence[object]]
_LINE_COMMENT = re.compile(r"--[^\n]*")
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_DISTINCT = re.compile(r"\bDISTINCT\b(?!\s+ON\b)", re.I)
_ROUND = re.compile(r"\bROUND\s*\(", re.I)


def _strip_round(sql: str) -> str:
    """ROUND(a, n) -> a, nested calls included (parentheses matched by depth)."""
    while found := _ROUND.search(sql):
        depth, i, comma = 1, found.end(), None
        while i < len(sql) and depth:
            ch = sql[i]
            depth += (ch == "(") - (ch == ")")
            if ch == "," and depth == 1 and comma is None:
                comma = i
            i += 1
        if depth:  # unbalanced: leave the rest alone
            break
        inner = sql[found.end() : comma if comma is not None else i - 1]
        sql = sql[: found.start()] + inner + sql[i:]
    return sql


def clean_sql(sql: str) -> str:
    sql = _BLOCK_COMMENT.sub(" ", _LINE_COMMENT.sub(" ", sql))
    sql = _DISTINCT.sub(" ", sql)
    return " ".join(_strip_round(sql).split())


def _round(value: object) -> object:
    if isinstance(value, Decimal | float) and not isinstance(value, bool):
        try:
            return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        except InvalidOperation:  # NaN / infinity: compare as is
            return value
    if isinstance(value, list | tuple):
        return [_round(v) for v in value]
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    return value


def normalize(cell: object) -> object:
    if isinstance(cell, date):  # datetime too: the time part is dropped, as upstream does
        return cell.strftime("%Y-%m-%d")
    if isinstance(cell, dict | list):
        return json.dumps(_round(cell), sort_keys=True, default=str)
    return _round(cell)


def official_match(gold: Rows, pred: Rows, order: bool) -> bool:
    if not gold or not pred:
        return False
    g = [tuple(normalize(c) for c in row) for row in gold]
    p = [tuple(normalize(c) for c in row) for row in pred]
    return g == p if order else set(g) == set(p)
