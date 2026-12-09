"""What gets stored for a finished question, read back from the events it emitted."""

from decimal import Decimal
from typing import cast

from erp_ask.domain.questions import Json, QuestionOutcome
from erp_ask.pipeline.context import QuestionContext
from erp_ask.services.recording_sink import RecordingSink


def outcome_from(status: str, ctx: QuestionContext, sink: RecordingSink) -> QuestionOutcome:
    retrieval = _data(sink, "retrieval")
    result = _data(sink, "result")
    answer = _data(sink, "answer")
    error = _data(sink, "error")
    return QuestionOutcome(
        status=status,
        sql=ctx.validated.sql if ctx.validated else ctx.sql,
        tables=cast(list[Json], retrieval.get("tables", [])),
        answer=cast(str | None, answer.get("summary")),
        assumptions=cast(list[str], answer.get("assumptions", [])),
        columns=cast(list[Json] | None, result.get("columns")),
        rows=cast(list[list[object]] | None, result.get("rows")),
        row_count=cast(int | None, result.get("row_count")),
        truncated=bool(result.get("truncated", False)),
        error_code=cast(str | None, error.get("code")),
        error=cast(str | None, error.get("message")),
        cost_inr=_decimal(answer.get("cost_inr")),
        latency_ms=cast(int | None, answer.get("latency_ms")),
    )


def _data(sink: RecordingSink, kind: str) -> Json:
    event = sink.last(kind)
    return event.data if event else {}


def _decimal(value: object) -> Decimal | None:
    return Decimal(str(value)) if isinstance(value, int | float) else None
