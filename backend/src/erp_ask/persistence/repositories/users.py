from datetime import datetime
from uuid import UUID

from sqlalchemy import Row, delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.models import GUEST_PREFIX, User, UserCredentials
from erp_ask.persistence.question_tables import feedback, questions
from erp_ask.persistence.tables import users


def _user(row: Row[tuple[object, ...]]) -> User:
    return User(id=row.id, username=row.username, is_admin=row.is_admin)


class SqlUserRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def get(self, user_id: UUID) -> User | None:
        async with self._engine.connect() as conn:
            row = (await conn.execute(select(users).where(users.c.id == user_id))).first()
        return _user(row) if row else None

    async def get_credentials(self, username: str) -> UserCredentials | None:
        query = select(users).where(users.c.username == username)
        async with self._engine.connect() as conn:
            row = (await conn.execute(query)).first()
        return UserCredentials(user=_user(row), password_hash=row.password_hash) if row else None

    async def add(self, user: User, password_hash: str) -> None:
        values = {
            "id": user.id,
            "username": user.username,
            "is_admin": user.is_admin,
            "password_hash": password_hash,
        }
        async with self._engine.begin() as conn:
            await conn.execute(insert(users).values(values))

    async def update(self, user: User, password_hash: str) -> None:
        stmt = update(users).where(users.c.id == user.id)
        async with self._engine.begin() as conn:
            await conn.execute(stmt.values(is_admin=user.is_admin, password_hash=password_hash))

    async def delete_guests_before(self, cutoff: datetime) -> int:
        """Delete old guests with their questions, feedback and sessions. Spend rows stay."""
        old = select(users.c.id).where(
            users.c.username.startswith(GUEST_PREFIX, autoescape=True),
            users.c.is_admin.is_(False),
            users.c.created_at < cutoff,
        )
        async with self._engine.begin() as conn:
            await conn.execute(delete(feedback).where(feedback.c.user_id.in_(old)))
            await conn.execute(delete(questions).where(questions.c.user_id.in_(old)))
            return (await conn.execute(delete(users).where(users.c.id.in_(old)))).rowcount
