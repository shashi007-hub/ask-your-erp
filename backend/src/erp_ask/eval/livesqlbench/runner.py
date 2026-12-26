"""Runs LiveSQLBench tasks through the real pipeline of one database and scores them the official
way: the app's SQL and the gold SQL are both cleaned (scoring.clean_sql) and run again."""

from collections.abc import Callable
from dataclasses import dataclass

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.errors import DomainError
from erp_ask.eval.bench_answer import answer, run_all
from erp_ask.eval.livesqlbench.scoring import clean_sql, official_match
from erp_ask.eval.livesqlbench.suite import LsbTask
from erp_ask.pipeline.config import PipelineConfig
from erp_ask.pipeline.factory import PipelineDeps
from erp_ask.sql.validator import SqlPolicy, validate

log = structlog.get_logger()
Rows = list[tuple[object, ...]]
MAX_ROWS, TIMEOUT_MS = 10_000, 60_000  # upstream: fetchmany(10000), statement_timeout 60s


@dataclass(frozen=True)
class LsbScore:
    id: str
    db_id: str
    config: str
    status: str  # answered | refused | failed
    ex: bool  # official check
    valid_sql: bool
    complete_set: bool  # every gold table reached the SQL writer's prompt
    context_tables: int
    attempts: int
    cost_inr: float
    latency_ms: int
    sql: str | None
    error: str | None
    error_code: str | None = None

    @property
    def provider_failed(self) -> bool:
        return self.error_code == "llm_unavailable"


async def gold_rows(engine: AsyncEngine, sqls: tuple[str, ...]) -> Rows:
    """BIRD's gold SQL, cleaned, as the read-only role; the last statement's rows count."""
    rows: Rows = []
    async with engine.connect() as conn:
        await conn.execute(text(f"SET statement_timeout = {TIMEOUT_MS}"))
        for sql in sqls:
            result = await conn.execute(text(clean_sql(sql).replace(":", r"\:")))
            rows = [tuple(r) for r in result.fetchmany(MAX_ROWS)] if result.returns_rows else []
        await conn.rollback()
    return rows


async def predicted_rows(deps: PipelineDeps, sql: str | None) -> Rows:
    """The app's SQL, cleaned the same way, re-validated (the validator stays in front) and run."""
    if not sql:
        return []
    try:
        validated = validate(clean_sql(sql), SqlPolicy(max_rows=MAX_ROWS))
        return [tuple(r) for r in (await deps.executor.run(validated)).rows]
    except DomainError:
        return []


async def run_one(
    task: LsbTask, config: PipelineConfig, deps: PipelineDeps, gold: Rows
) -> LsbScore:
    a = await answer(task.question, config, deps)
    ex = a.valid_sql and official_match(gold, await predicted_rows(deps, a.sql), task.order)
    return LsbScore(
        id=task.id, db_id=task.db_id, config=config.name, status=a.status, ex=ex,
        valid_sql=a.valid_sql, complete_set=set(task.gold_tables) <= a.tables,
        context_tables=len(a.tables), attempts=a.attempts, cost_inr=a.cost_inr,
        latency_ms=a.latency_ms, sql=a.sql, error=a.error, error_code=a.error_code,
    )  # fmt: skip


async def run_many(
    tasks: list[tuple[LsbTask, Rows]],
    config: PipelineConfig,
    deps: PipelineDeps,
    concurrency: int,
    on_score: Callable[[LsbScore], None],
) -> list[LsbScore]:
    async def score(item: tuple[LsbTask, Rows]) -> LsbScore:
        result = await run_one(item[0], config, deps, item[1])
        log.info("lsb_question", id=item[0].id, config=config.name, ok=result.ex)
        return result

    return await run_all(tasks, score, concurrency, on_score)
