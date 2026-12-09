"""Events the pipeline emits; the API streams them as SSE (docs/05-api-spec.md)."""

from dataclasses import dataclass, field
from typing import Literal, Protocol
from uuid import UUID

EventType = Literal["stage", "retrieval", "sql", "retry", "result", "answer", "error", "done"]
Stage = Literal["retrieving", "generating", "validating", "executing", "summarizing"]


@dataclass(frozen=True)
class PipelineEvent:
    type: EventType
    data: dict[str, object] = field(default_factory=dict)


class EventSink(Protocol):
    async def emit(self, question_id: UUID, event: PipelineEvent) -> None: ...


class QuestionCosts(Protocol):
    """What one question cost so far, from llm_calls: (inr, prompt_tokens, completion_tokens)."""

    async def for_question(self, question_id: UUID) -> tuple[float, int, int]: ...
