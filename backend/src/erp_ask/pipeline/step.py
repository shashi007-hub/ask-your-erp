"""A pipeline step reads and writes the context. Steps never emit events or retry themselves."""

from typing import Protocol

from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage


class Step(Protocol):
    stage: Stage

    async def run(self, ctx: QuestionContext) -> None: ...
