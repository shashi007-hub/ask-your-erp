import dataclasses

from erp_ask.domain.errors import UnsafeSqlError
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage
from erp_ask.sql.validator import SqlPolicy, validate


class ValidateSql:
    stage: Stage = "validating"

    def __init__(self, policy: SqlPolicy, restrict_tables: bool = False) -> None:
        self._policy = policy
        self._restrict = restrict_tables  # eval: retrieval misses must not be hidden

    def _policy_for(self, ctx: QuestionContext) -> SqlPolicy:
        if not self._restrict:
            return self._policy
        allowed = frozenset(s.table.name for s in ctx.tables)
        return dataclasses.replace(self._policy, allowed_tables=allowed)

    async def run(self, ctx: QuestionContext) -> None:
        if ctx.sql is None:
            raise UnsafeSqlError("No SQL to validate")
        ctx.validated = validate(ctx.sql, self._policy_for(ctx))
