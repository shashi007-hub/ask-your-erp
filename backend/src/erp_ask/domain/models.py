"""Immutable value objects that move between services, repositories and the API."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

GUEST_PREFIX = "guest-"


@dataclass(frozen=True)
class User:
    id: UUID
    username: str
    is_admin: bool


@dataclass(frozen=True)
class UserCredentials:
    user: User
    password_hash: str


@dataclass(frozen=True)
class SessionRecord:
    id: UUID
    user_id: UUID
    expires_at: datetime
    revoked_at: datetime | None = None

    def is_active(self, now: datetime) -> bool:
        return self.revoked_at is None and now < self.expires_at


@dataclass(frozen=True)
class LlmCall:
    """One metered LLM call, as stored in llm_calls."""

    step: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int
    reasoning_tokens: int
    tokens_estimated: bool
    cost_inr: Decimal
    latency_ms: int
    at: datetime
    prompt_version: str | None = None
    question_id: UUID | None = None
    index_job_id: UUID | None = None
    cached: bool = False


@dataclass(frozen=True)
class BudgetSettings:
    monthly_inr: Decimal
    hard_stop: bool
