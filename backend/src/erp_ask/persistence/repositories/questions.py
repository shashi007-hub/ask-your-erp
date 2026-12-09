"""Questions, question events and feedback in the app DB."""

from dataclasses import asdict
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.questions import QuestionOutcome, QuestionRecord, StoredEvent
from erp_ask.persistence.question_tables import feedback, question_events, questions

OUTCOME_FIELDS = tuple(QuestionOutcome.__dataclass_fields__)


class SqlQuestionRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def create(self, record: QuestionRecord) -> None:
        values = {
            "id": record.id,
            "user_id": record.user_id,
            "question": record.question,
            "status": record.status,
            "config": record.config,
            "created_at": record.created_at,
        }
        async with self._engine.begin() as conn:
            await conn.execute(insert(questions).values(**values))

    async def finish(self, question_id: UUID, outcome: QuestionOutcome) -> None:
        stmt = update(questions).where(questions.c.id == question_id)
        async with self._engine.begin() as conn:
            await conn.execute(
                stmt.values(**asdict(outcome), finished_at=datetime.now().astimezone())
            )

    async def get(self, question_id: UUID, user_id: UUID) -> QuestionRecord | None:
        stmt = select(questions).where(
            questions.c.id == question_id, questions.c.user_id == user_id
        )
        async with self._engine.connect() as conn:
            row = (await conn.execute(stmt)).first()
        return _record(row) if row else None

    async def recent(
        self, user_id: UUID, limit: int, before: datetime | None, text: str | None
    ) -> list[QuestionRecord]:
        stmt = select(questions).where(questions.c.user_id == user_id)
        if before is not None:
            stmt = stmt.where(questions.c.created_at < before)
        if text:
            stmt = stmt.where(questions.c.question.ilike(f"%{_escape_like(text)}%", escape="\\"))
        stmt = stmt.order_by(questions.c.created_at.desc()).limit(limit)
        async with self._engine.connect() as conn:
            return [_record(r) for r in (await conn.execute(stmt)).all()]

    async def add_event(self, question_id: UUID, event: StoredEvent) -> None:
        values = {
            "question_id": question_id,
            "seq": event.seq,
            "type": event.type,
            "data": event.data,
        }
        async with self._engine.begin() as conn:
            await conn.execute(insert(question_events).values(**values))

    async def events(self, question_id: UUID, after_seq: int) -> list[StoredEvent]:
        c = question_events.c
        stmt = select(c.seq, c.type, c.data).where(c.question_id == question_id, c.seq > after_seq)
        async with self._engine.connect() as conn:
            rows = (await conn.execute(stmt.order_by(c.seq))).all()
        return [StoredEvent(r.seq, r.type, r.data) for r in rows]

    async def save_feedback(
        self, question_id: UUID, user_id: UUID, rating: int, comment: str | None
    ) -> None:
        values = {
            "question_id": question_id,
            "user_id": user_id,
            "rating": rating,
            "comment": comment,
        }
        stmt = pg_insert(feedback).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=["question_id", "user_id"],
            set_={"rating": rating, "comment": comment, "at": datetime.now().astimezone()},
        )
        async with self._engine.begin() as conn:
            await conn.execute(stmt)


def _record(row: Row[Any]) -> QuestionRecord:
    data = row._mapping
    outcome = None
    if data["status"] != "running":
        outcome = QuestionOutcome(**{f: data[f] for f in OUTCOME_FIELDS})
    return QuestionRecord(
        id=data["id"],
        user_id=data["user_id"],
        question=data["question"],
        status=data["status"],
        created_at=data["created_at"],
        config=data["config"],
        outcome=outcome,
    )


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
