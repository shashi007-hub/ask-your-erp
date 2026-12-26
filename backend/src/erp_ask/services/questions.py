"""Ask a question: store it, run the pipeline in the background, record the outcome."""

import asyncio
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

import structlog

from erp_ask.domain.errors import DomainError, NotFoundError, RateLimitedError
from erp_ask.domain.ports import Clock
from erp_ask.domain.questions import QuestionRecord, QuestionRepository, StoredEvent
from erp_ask.llm.budget import BudgetGuard
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.pipeline.events import PipelineEvent
from erp_ask.pipeline.factory import PipelineDeps, new_context, run_question
from erp_ask.services.event_broker import EventBroker
from erp_ask.services.question_outcome import outcome_from
from erp_ask.services.recording_sink import RecordingSink

log = structlog.get_logger()


class UnknownConfigError(DomainError):
    code = "validation_error"


@dataclass(frozen=True)
class QuestionServiceDeps:
    repo: QuestionRepository
    broker: EventBroker
    pipeline: PipelineDeps
    configs: dict[str, PipelineConfig]
    default_config: str
    budget: BudgetGuard
    clock: Clock
    max_running: int = 4


class QuestionService:
    def __init__(self, deps: QuestionServiceDeps) -> None:
        self._d = deps
        self._running: dict[UUID, asyncio.Task[None]] = {}
        self._starting = 0

    def is_running(self, question_id: UUID) -> bool:
        return question_id in self._running

    async def ask(self, user_id: UUID, question: str, config_name: str = "default") -> UUID:
        config = self.config(config_name)
        self._d.pipeline.schema.retriever(config)  # 409 now rather than a failed run later
        await self._d.budget.ensure_available()  # 402 now rather than a failed run later
        record = QuestionRecord(uuid4(), user_id, question.strip(), "running", self._d.clock.now())
        if len(self._running) + self._starting >= self._d.max_running:
            raise RateLimitedError("The server is busy with other questions. Try again shortly.")
        self._starting += 1  # no await since the check, so two requests cannot take one slot
        try:
            await self._d.repo.create(replace(record, config=config.name))
        finally:
            self._starting -= 1
        task = asyncio.create_task(self._run(record.id, record.question, config))
        self._running[record.id] = task
        task.add_done_callback(lambda _: self._running.pop(record.id, None))
        return record.id

    async def rerun(self, user_id: UUID, question_id: UUID) -> UUID:
        record = await self.get(user_id, question_id)
        return await self.ask(user_id, record.question, record.config)

    async def get(self, user_id: UUID, question_id: UUID) -> QuestionRecord:
        record = await self._d.repo.get(question_id, user_id)
        if record is None:
            raise NotFoundError("Question not found")
        return record

    async def recent(
        self, user_id: UUID, limit: int, before: datetime | None, text: str | None
    ) -> list[QuestionRecord]:
        return await self._d.repo.recent(user_id, limit, before, text)

    async def feedback(
        self, user_id: UUID, question_id: UUID, rating: int, comment: str | None
    ) -> None:
        await self.get(user_id, question_id)
        await self._d.repo.save_feedback(question_id, user_id, rating, comment)

    async def stored_events(self, question_id: UUID, after_seq: int) -> list[StoredEvent]:
        return await self._d.repo.events(question_id, after_seq)

    def config(self, name: str) -> PipelineConfig:
        key = self._d.default_config if name == "default" else name
        if key not in self._d.configs:
            raise UnknownConfigError(f"Unknown pipeline config: {name}")
        return self._d.configs[key]

    async def _run(self, question_id: UUID, question: str, config: PipelineConfig) -> None:
        sink = RecordingSink(self._d.repo, self._d.broker)
        ctx = new_context(question_id, question)
        try:
            status = await run_question(self._d.pipeline, config, ctx, sink)
        except Exception:  # a bug, not a domain error: still close the stream and the record
            log.exception("pipeline_crashed", question_id=str(question_id))
            error: dict[str, object] = {
                "code": "internal_error",
                "message": "Something went wrong.",
            }
            await sink.emit(question_id, PipelineEvent("error", error))
            await sink.emit(question_id, PipelineEvent("done", {"status": "failed"}))
            status = "failed"
        outcome = outcome_from(status, ctx, sink)
        if outcome.cost_inr is None:
            cost, _, _ = await self._d.pipeline.costs.for_question(question_id)
            outcome = replace(outcome, cost_inr=Decimal(str(cost)))
        await self._d.repo.finish(question_id, outcome)
        log.info("question_finished", question_id=str(question_id), status=status)
