"""Fan-out check: an aggregate over a header table while one of its line tables is joined.

`SUM(sale_order.amount_total)` with `JOIN sale_order_line` counts each order once per line. The
join graph knows which tables are children of which, so this is a structural check on the SQL,
not a guess from the numbers. Findings become a sanity retry hint.
"""

from collections.abc import Callable

import sqlglot
from sqlglot import exp

ChildrenOf = Callable[[str], set[str]]
AGGREGATES = (exp.Sum, exp.Avg, exp.Count)


def fanout_findings(sql: str, children_of: ChildrenOf) -> list[str]:
    try:
        root = sqlglot.parse_one(sql, read="postgres")
    except sqlglot.errors.ParseError:
        return []
    findings: list[str] = []
    for select in root.find_all(exp.Select):
        aliases = _direct_tables(select)
        tables = set(aliases.values())
        for agg in select.find_all(*AGGREGATES):
            if agg.find_ancestor(exp.Select) is not select or _distinct(agg):
                continue
            column = agg.find(exp.Column)
            if column is None or not column.table or column.name == "id":
                continue
            parent = aliases.get(column.table.lower())
            lines = sorted(children_of(parent) & tables) if parent else []
            if lines:
                findings.append(
                    f"{agg.sql()} aggregates {parent} while joining {', '.join(lines)} "
                    f"(several rows per {parent}): totals are multiplied. Aggregate the line table "
                    f"or filter {parent} with EXISTS instead of joining"
                )
    return findings


def _direct_tables(select: exp.Select) -> dict[str, str]:
    """alias (or name) -> table, for tables in this SELECT's own FROM and JOINs only."""
    sources = [select.args.get("from_"), *(select.args.get("joins") or [])]
    found: dict[str, str] = {}
    for source in sources:
        table = source.this if source is not None else None
        if isinstance(table, exp.Table) and table.name:
            found[(table.alias or table.name).lower()] = table.name.lower()
    return found


def _distinct(agg: exp.Expr) -> bool:
    return isinstance(agg.this, exp.Distinct)
