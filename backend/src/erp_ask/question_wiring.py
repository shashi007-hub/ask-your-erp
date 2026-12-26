"""Wiring for asking questions: schema index, pipeline, event broker, service (composition root)."""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.auth.rate_limit import RateLimiter
from erp_ask.domain.ports import BudgetRepository, Clock, LlmCallRepository
from erp_ask.domain.questions import QuestionRepository
from erp_ask.llm.budget import BudgetGuard
from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.pipeline.config import load_pipeline_configs
from erp_ask.pipeline.factory import PipelineDeps
from erp_ask.services.event_broker import EventBroker
from erp_ask.services.questions import QuestionService, QuestionServiceDeps
from erp_ask.services.schema_index import SchemaIndex
from erp_ask.settings import Settings
from erp_ask.sql.executor import ReadOnlyExecutor
from erp_ask.sql.validator import SqlPolicy


@dataclass(frozen=True)
class QuestionParts:
    service: QuestionService
    schema: SchemaIndex
    broker: EventBroker
    limiter: RateLimiter  # questions per user per minute
    ip_limiter: RateLimiter  # questions per IP per day (visitors may share one account)
    pipeline: PipelineDeps


@dataclass(frozen=True)
class QuestionInputs:
    settings: Settings
    erp_db: AsyncEngine
    llm: LLMClient
    models: ModelCatalog
    schema: SchemaIndex
    questions: QuestionRepository
    calls: LlmCallRepository
    budget: BudgetRepository
    clock: Clock


def build_question_parts(i: QuestionInputs) -> QuestionParts:
    schema = i.schema
    pipeline = PipelineDeps(
        llm=i.llm,
        models=i.models,
        schema=schema,
        executor=ReadOnlyExecutor(i.erp_db, i.settings.erp_statement_timeout_ms),
        policy=SqlPolicy(max_rows=i.settings.erp_max_rows),
        costs=i.calls,
    )
    broker = EventBroker()
    deps = QuestionServiceDeps(
        repo=i.questions,
        broker=broker,
        pipeline=pipeline,
        configs=load_pipeline_configs(i.settings.pipeline_config_dir),
        default_config=i.settings.default_pipeline,
        budget=BudgetGuard(i.budget, i.calls, i.clock, i.settings.daily_budget_inr),
        clock=i.clock,
        max_running=i.settings.max_concurrent_questions,
    )
    limiter = RateLimiter(i.settings.questions_per_minute, timedelta(minutes=1), i.clock)
    ip_limiter = RateLimiter(
        i.settings.questions_per_day_per_ip,
        timedelta(days=1),
        i.clock,
        message="You have reached today's question limit. Try again tomorrow.",
    )
    return QuestionParts(QuestionService(deps), schema, broker, limiter, ip_limiter, pipeline)
