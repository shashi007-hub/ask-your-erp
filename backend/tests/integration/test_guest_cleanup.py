"""Old guests and everything they own are deleted; everyone else is untouched."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.models import SessionRecord, User
from erp_ask.domain.questions import QuestionRecord
from erp_ask.persistence.question_tables import questions
from erp_ask.persistence.repositories.questions import SqlQuestionRepository
from erp_ask.persistence.repositories.sessions import SqlSessionRepository
from erp_ask.persistence.repositories.users import SqlUserRepository
from erp_ask.persistence.tables import users

pytestmark = pytest.mark.integration
NOW = datetime.now(UTC)


async def add_user(engine: AsyncEngine, name: str, age_days: int) -> UUID:
    user = User(uuid4(), name, is_admin=False)
    await SqlUserRepository(engine).add(user, "!")
    created = update(users).where(users.c.id == user.id)
    async with engine.begin() as conn:
        await conn.execute(created.values(created_at=NOW - timedelta(days=age_days)))
    await SqlSessionRepository(engine).add(SessionRecord(uuid4(), user.id, NOW))
    repo, record = (
        SqlQuestionRepository(engine),
        QuestionRecord(uuid4(), user.id, "q", "running", NOW),
    )
    await repo.create(record)
    await repo.save_feedback(record.id, user.id, 1, None)
    return user.id


async def test_only_old_guests_are_deleted(app_test_db: AsyncEngine) -> None:
    old = await add_user(app_test_db, "guest-old", 10)
    fresh = await add_user(app_test_db, "guest-new", 1)
    named = await add_user(app_test_db, "guestbook", 100)
    repo = SqlUserRepository(app_test_db)

    assert await repo.delete_guests_before(NOW - timedelta(days=7)) == 1
    assert await repo.get(old) is None
    assert await repo.get(fresh) and await repo.get(named)
    async with app_test_db.connect() as conn:
        assert (await conn.execute(select(func.count()).select_from(questions))).scalar_one() == 2
