from datetime import datetime
from uuid import UUID

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.domain.models import SessionRecord
from erp_ask.persistence.tables import sessions


class SqlSessionRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def add(self, session: SessionRecord) -> None:
        values = {"id": session.id, "user_id": session.user_id, "expires_at": session.expires_at}
        async with self._engine.begin() as conn:
            await conn.execute(insert(sessions).values(values))

    async def get(self, session_id: UUID) -> SessionRecord | None:
        query = select(sessions).where(sessions.c.id == session_id)
        async with self._engine.connect() as conn:
            row = (await conn.execute(query)).first()
        if row is None:
            return None
        return SessionRecord(
            id=row.id, user_id=row.user_id, expires_at=row.expires_at, revoked_at=row.revoked_at
        )

    async def revoke(self, session_id: UUID, at: datetime) -> None:
        stmt = update(sessions).where(sessions.c.id == session_id).values(revoked_at=at)
        async with self._engine.begin() as conn:
            await conn.execute(stmt)
