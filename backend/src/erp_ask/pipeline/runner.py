"""Runs the steps in order, emits events, and owns the generate -> validate -> execute retries."""

import time
from dataclasses import dataclass

import structlog

from erp_ask.domain.errors import DomainError, SqlExecutionError, UnsafeSqlError
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.event_data import answer_data, result_data, retrieval_data
from erp_ask.pipeline.events import EventSink, PipelineEvent, QuestionCosts
from erp_ask.pipeline.step import Step

log = structlog.get_logger()
RETRYABLE = (UnsafeSqlError, SqlExecutionError)


@dataclass(frozen=True)
class PipelineSteps:
    retrieve: Step
    generate: Step
    validate: Step
    execute: Step
    summarize: Step
    prepare: tuple[Step, ...] = ()  # after retrieval: join expansion, rules and examples (P3)


class PipelineRunner:
    def __init__(
        self, steps: PipelineSteps, sink: EventSink, costs: QuestionCosts, max_retries: int = 2
    ) -> None:
        self._steps, self._sink, self._costs, self._max_retries = steps, sink, costs, max_retries

    async def run(self, ctx: QuestionContext) -> str:
        """Answer the question; returns the final status: answered | refused | failed."""
        started = time.perf_counter()
        stage = "retrieving"
        try:
            await self._run_step(ctx, self._steps.retrieve)
            for step in self._steps.prepare:
                await step.run(ctx)
            await self._emit(ctx, "retrieval", retrieval_data(ctx))
            stage = "generating"
            if ctx.refusal is None:  # a prepare step (confidence gate) may refuse early
                await self._sql_loop(ctx)
            if ctx.refusal is None:
                stage = "summarizing"
                await self._run_step(ctx, self._steps.summarize)
            status = "refused" if ctx.refusal is not None else "answered"
            await self._emit(ctx, "answer", await self._answer(ctx, started))
        except DomainError as exc:
            log.warning("pipeline_failed", code=exc.code, stage=stage, attempt=ctx.attempt)
            await self._emit(
                ctx, "error", {"code": exc.code, "message": exc.message, "stage": stage}
            )
            status = "failed"
        await self._emit(ctx, "done", {"status": status})
        return status

    async def _sql_loop(self, ctx: QuestionContext) -> None:
        sanity_retry_used = False
        while True:
            try:
                await self._attempt(ctx)
            except RETRYABLE as exc:
                if ctx.attempt > self._max_retries:
                    raise
                await self._retry(ctx, exc.message)
                continue
            if ctx.refusal is not None:
                return
            sanity = ctx.sanity
            can_retry = not sanity_retry_used and ctx.attempt <= self._max_retries
            if sanity is not None and sanity.suspicious and can_retry:
                sanity_retry_used = True
                await self._retry(ctx, sanity.as_hint())
                continue
            await self._emit(ctx, "result", result_data(ctx))
            return

    async def _attempt(self, ctx: QuestionContext) -> None:
        await self._run_step(ctx, self._steps.generate)
        if ctx.refusal is not None:
            return
        await self._emit(ctx, "sql", {"sql": ctx.sql, "attempt": ctx.attempt})
        await self._run_step(ctx, self._steps.validate)
        await self._run_step(ctx, self._steps.execute)

    async def _retry(self, ctx: QuestionContext, reason: str) -> None:
        await self._emit(ctx, "retry", {"attempt": ctx.attempt, "reason": reason})
        ctx.start_retry(reason)

    async def _run_step(self, ctx: QuestionContext, step: Step) -> None:
        await self._emit(ctx, "stage", {"stage": step.stage, "attempt": ctx.attempt})
        await step.run(ctx)

    async def _answer(self, ctx: QuestionContext, started: float) -> dict[str, object]:
        cost, prompt, completion = await self._costs.for_question(ctx.question_id)
        latency = int((time.perf_counter() - started) * 1000)
        return answer_data(ctx, cost, (prompt, completion), latency)

    async def _emit(self, ctx: QuestionContext, kind: str, data: dict[str, object]) -> None:
        await self._sink.emit(ctx.question_id, PipelineEvent(kind, data))  # type: ignore[arg-type]
