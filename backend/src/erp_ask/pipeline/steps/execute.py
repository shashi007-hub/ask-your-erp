from collections.abc import Callable
from typing import Protocol

from erp_ask.domain.errors import UnsafeSqlError
from erp_ask.domain.results import ResultSet
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage
from erp_ask.sql.sanity import SanityReport, check
from erp_ask.sql.validator import ValidatedSql


class SqlExecutor(Protocol):
    async def run(self, query: ValidatedSql) -> ResultSet: ...


class Execute:
    stage: Stage = "executing"

    def __init__(
        self, executor: SqlExecutor, fanout: Callable[[str], list[str]] | None = None
    ) -> None:
        self._executor = executor
        self._fanout = fanout  # structural double-counting check (P3); None = off

    async def run(self, ctx: QuestionContext) -> None:
        if ctx.validated is None:  # the runner always validates first; never run raw SQL
            raise UnsafeSqlError("Refusing to run SQL that was not validated")
        ctx.result = await self._executor.run(ctx.validated)
        report = check(ctx.result)
        extra = self._fanout(ctx.validated.sql) if self._fanout else []
        ctx.sanity = SanityReport(report.findings + tuple(extra))
