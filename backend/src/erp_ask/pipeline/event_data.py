"""Builds the JSON payloads of pipeline events from the context (shapes: docs/05-api-spec.md)."""

from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.json_cells import json_cell


def retrieval_data(ctx: QuestionContext) -> dict[str, object]:
    tables = [
        {"name": s.table.name, "score": round(s.score, 4), "reason": s.reason} for s in ctx.tables
    ]
    rules = [{"key": r.key, "text": r.text} for r in ctx.rules]
    return {"tables": tables, "rules": rules, "examples": len(ctx.examples)}


def result_data(ctx: QuestionContext) -> dict[str, object]:
    result = ctx.result
    if result is None:
        return {"columns": [], "rows": [], "row_count": 0, "truncated": False}
    return {
        "columns": [
            {"name": name, "type": _column_type(result.rows, i)}
            for i, name in enumerate(result.columns)
        ],
        "rows": [[json_cell(v) for v in row] for row in result.rows],
        "row_count": result.row_count,
        "truncated": result.truncated,
    }


def answer_data(
    ctx: QuestionContext, cost_inr: float, tokens: tuple[int, int], latency_ms: int
) -> dict[str, object]:
    return {
        "summary": ctx.refusal if ctx.refusal is not None else ctx.summary or "",
        "assumptions": ctx.assumptions,
        "cost_inr": cost_inr,
        "tokens": {"prompt": tokens[0], "completion": tokens[1]},
        "latency_ms": latency_ms,
    }


def _column_type(rows: tuple[tuple[object, ...], ...], index: int) -> str:
    """number | text | date | boolean | json, from the first non-null value."""
    for row in rows:
        value = row[index]
        if value is not None:
            return _kind(value)
    return "text"


def _kind(value: object) -> str:
    from datetime import date
    from decimal import Decimal

    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int | float | Decimal):
        return "number"
    if isinstance(value, date):
        return "date"
    if isinstance(value, dict | list):
        return "json"
    return "text"
