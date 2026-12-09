"""Ports: what the application needs from the outside world. Adapters implement these."""

from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from erp_ask.domain.models import BudgetSettings, LlmCall, SessionRecord, User, UserCredentials


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class UserRepository(Protocol):
    async def get(self, user_id: UUID) -> User | None: ...
    async def get_credentials(self, username: str) -> UserCredentials | None: ...
    async def add(self, user: User, password_hash: str) -> None: ...


class SessionRepository(Protocol):
    async def add(self, session: SessionRecord) -> None: ...
    async def get(self, session_id: UUID) -> SessionRecord | None: ...
    async def revoke(self, session_id: UUID, at: datetime) -> None: ...


class LlmCallRepository(Protocol):
    async def add(self, call: LlmCall) -> None: ...
    async def total_cost_since(self, since: datetime) -> Decimal: ...
    async def for_question(self, question_id: UUID) -> tuple[float, int, int]: ...
    async def for_index_job(self, job_id: UUID) -> float: ...


class BudgetRepository(Protocol):
    async def get(self) -> BudgetSettings | None: ...
    async def save(self, budget: BudgetSettings) -> None: ...


class Embedder(Protocol):
    """Text -> unit-length vectors. CPU-bound: callers run it in a thread."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...
