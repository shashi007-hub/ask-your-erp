"""In-memory QuestionRepository for API tests."""

from dataclasses import replace
from datetime import datetime
from uuid import UUID

from erp_ask.domain.questions import QuestionOutcome, QuestionRecord, StoredEvent


class MemoryQuestions:
    def __init__(self) -> None:
        self.records: dict[UUID, QuestionRecord] = {}
        self.event_log: dict[UUID, list[StoredEvent]] = {}
        self.feedback: dict[tuple[UUID, UUID], tuple[int, str | None]] = {}

    async def create(self, record: QuestionRecord) -> None:
        self.records[record.id] = record

    async def finish(self, question_id: UUID, outcome: QuestionOutcome) -> None:
        record = self.records[question_id]
        self.records[question_id] = replace(record, status=outcome.status, outcome=outcome)

    async def get(self, question_id: UUID, user_id: UUID) -> QuestionRecord | None:
        record = self.records.get(question_id)
        return record if record and record.user_id == user_id else None

    async def recent(
        self, user_id: UUID, limit: int, before: datetime | None, text: str | None
    ) -> list[QuestionRecord]:
        mine = [r for r in self.records.values() if r.user_id == user_id]
        mine = [r for r in mine if before is None or r.created_at < before]
        mine = [r for r in mine if not text or text.lower() in r.question.lower()]
        return sorted(mine, key=lambda r: r.created_at, reverse=True)[:limit]

    async def add_event(self, question_id: UUID, event: StoredEvent) -> None:
        self.event_log.setdefault(question_id, []).append(event)

    async def events(self, question_id: UUID, after_seq: int) -> list[StoredEvent]:
        return [e for e in self.event_log.get(question_id, []) if e.seq > after_seq]

    async def save_feedback(
        self, question_id: UUID, user_id: UUID, rating: int, comment: str | None
    ) -> None:
        self.feedback[(question_id, user_id)] = (rating, comment)
