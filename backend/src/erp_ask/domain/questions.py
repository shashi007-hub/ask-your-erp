"""Question records as stored, plus the outcome written when the pipeline finishes."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

Json = dict[str, object]


@dataclass(frozen=True)
class QuestionOutcome:
    status: str  # answered | refused | failed
    sql: str | None = None
    tables: list[Json] = field(default_factory=list)
    answer: str | None = None
    assumptions: list[str] = field(default_factory=list)
    columns: list[Json] | None = None
    rows: list[list[object]] | None = None
    row_count: int | None = None
    truncated: bool = False
    error_code: str | None = None
    error: str | None = None
    cost_inr: Decimal | None = None
    latency_ms: int | None = None


@dataclass(frozen=True)
class QuestionRecord:
    id: UUID
    user_id: UUID
    question: str
    status: str
    created_at: datetime
    config: str = "default"
    outcome: QuestionOutcome | None = None  # None while running


@dataclass(frozen=True)
class StoredEvent:
    seq: int
    type: str
    data: Json


class QuestionRepository(Protocol):
    async def create(self, record: QuestionRecord) -> None: ...
    async def finish(self, question_id: UUID, outcome: QuestionOutcome) -> None: ...
    async def get(self, question_id: UUID, user_id: UUID) -> QuestionRecord | None: ...
    async def recent(
        self, user_id: UUID, limit: int, before: datetime | None, text: str | None
    ) -> list[QuestionRecord]: ...
    async def add_event(self, question_id: UUID, event: StoredEvent) -> None: ...
    async def events(self, question_id: UUID, after_seq: int) -> list[StoredEvent]: ...
    async def save_feedback(
        self, question_id: UUID, user_id: UUID, rating: int, comment: str | None
    ) -> None: ...
