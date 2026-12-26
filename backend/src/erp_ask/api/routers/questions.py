"""/api/questions: ask, stream progress (SSE), history, rerun, feedback, CSV export."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from erp_ask.api.client_ip import client_key
from erp_ask.api.deps import ContainerDep, CsrfPrincipalDep, PrincipalDep
from erp_ask.api.schemas.questions import (
    AskIn,
    FeedbackIn,
    QuestionCreatedOut,
    QuestionDetailOut,
    QuestionPageOut,
    detail_out,
    summary_out,
)
from erp_ask.api.sse import sse_stream
from erp_ask.auth.service import Principal
from erp_ask.container import Container
from erp_ask.domain.errors import DomainError, ForbiddenError
from erp_ask.services.question_csv import result_csv
from erp_ask.services.question_stream import question_events

router = APIRouter(prefix="/questions", tags=["questions"])


class BadCursorError(DomainError):
    code = "validation_error"


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def ask(
    body: AskIn, request: Request, principal: CsrfPrincipalDep, c: ContainerDep
) -> QuestionCreatedOut:
    _check_config(c, principal, body.config)
    _check_limits(c, principal, request)
    qid = await c.questions.service.ask(principal.user.id, body.question, body.config)
    return QuestionCreatedOut(question_id=qid)


@router.get("")
async def history(
    principal: PrincipalDep,
    c: ContainerDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> QuestionPageOut:
    before = _parse_cursor(cursor)
    records = await c.questions.service.recent(principal.user.id, limit, before, q)
    next_cursor = records[-1].created_at.isoformat() if len(records) == limit else None
    return QuestionPageOut(items=[summary_out(r) for r in records], next_cursor=next_cursor)


@router.get("/{question_id}")
async def detail(question_id: UUID, principal: PrincipalDep, c: ContainerDep) -> QuestionDetailOut:
    return detail_out(await c.questions.service.get(principal.user.id, question_id))


@router.get("/{question_id}/events")
async def events(
    question_id: UUID,
    principal: PrincipalDep,
    c: ContainerDep,
    last_event_id: Annotated[int | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    service = c.questions.service
    await service.get(principal.user.id, question_id)  # 404 before the stream starts
    stream = question_events(
        service, c.questions.broker, (principal.user.id, question_id), last_event_id or 0
    )
    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(sse_stream(stream), media_type="text/event-stream", headers=headers)


@router.post("/{question_id}/rerun", status_code=status.HTTP_202_ACCEPTED)
async def rerun(
    question_id: UUID, request: Request, principal: CsrfPrincipalDep, c: ContainerDep
) -> QuestionCreatedOut:
    record = await c.questions.service.get(principal.user.id, question_id)
    _check_config(c, principal, record.config)
    _check_limits(c, principal, request)
    return QuestionCreatedOut(
        question_id=await c.questions.service.rerun(principal.user.id, question_id)
    )


@router.post("/{question_id}/feedback", status_code=status.HTTP_204_NO_CONTENT)
async def feedback(
    question_id: UUID, body: FeedbackIn, principal: CsrfPrincipalDep, c: ContainerDep
) -> Response:
    if body.rating == 0:
        raise BadCursorError("rating must be -1 or 1")
    await c.questions.service.feedback(principal.user.id, question_id, body.rating, body.comment)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{question_id}/result.csv")
async def csv_export(question_id: UUID, principal: PrincipalDep, c: ContainerDep) -> Response:
    record = await c.questions.service.get(principal.user.id, question_id)
    headers = {"Content-Disposition": f'attachment; filename="answer-{question_id}.csv"'}
    return Response(result_csv(record), media_type="text/csv; charset=utf-8", headers=headers)


def _check_config(c: Container, principal: Principal, config: str) -> None:
    """The other pipelines exist for evals: some send the whole schema or run a slow reranker."""
    if not principal.user.is_admin and config not in ("default", c.settings.default_pipeline):
        raise ForbiddenError("Only an admin can choose a pipeline.")


def _check_limits(c: Container, principal: Principal, request: Request) -> None:
    # IP first: a blocked visitor must not use up the per-minute quota of a shared account.
    c.questions.ip_limiter.hit(client_key(request))
    c.questions.limiter.hit(str(principal.user.id))


def _parse_cursor(cursor: str | None) -> datetime | None:
    if not cursor:
        return None
    try:
        return datetime.fromisoformat(cursor)
    except ValueError as exc:
        raise BadCursorError("Invalid cursor") from exc
