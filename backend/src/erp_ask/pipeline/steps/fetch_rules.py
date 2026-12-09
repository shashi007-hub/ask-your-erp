"""Finds the business rules and verified examples that match the question (P3 rows 7-8).

Tables a chosen rule or example relies on are added to the prompt (reason "rule"), so the SQL
writer can follow the rule even when retrieval did not rank that table.
"""

import re
from collections.abc import Awaitable, Callable

from erp_ask.domain.cards import Card
from erp_ask.domain.errors import UnsafeSqlError
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage
from erp_ask.pipeline.steps.expand_joins import BridgeFor
from erp_ask.sql.validator import SqlPolicy, validate

CardSearch = Callable[[str, str, int], Awaitable[list[Card]]]  # (question, kind, k)
_WORD = re.compile(r"[a-z_][a-z0-9_]*")


class FetchRules:
    stage: Stage = "retrieving"

    def __init__(
        self, search: CardSearch, bridge_for: BridgeFor, rules: int = 3, examples: int = 0
    ) -> None:
        self._search = search
        self._bridge_for = bridge_for
        self._rules = rules
        self._examples = examples

    async def run(self, ctx: QuestionContext) -> None:
        if self._rules:
            ctx.rules = await self._search(ctx.question, "glossary", self._rules)
        if self._examples:
            ctx.examples = await self._search(ctx.question, "example", self._examples)
        for table in self._tables_named(ctx):
            if all(t.table.name != table for t in ctx.tables):
                bridge = self._bridge_for(table)
                if bridge is not None:
                    ctx.tables.append(bridge)

    def _tables_named(self, ctx: QuestionContext) -> list[str]:
        names: list[str] = []
        for rule in ctx.rules:
            names += [w for w in _WORD.findall(rule.text) if "_" in w]  # table-like words
        for example in ctx.examples:
            try:
                names += list(validate(example.description, SqlPolicy(max_rows=1)).tables)
            except UnsafeSqlError:
                continue
        return list(dict.fromkeys(names))
