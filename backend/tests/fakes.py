"""In-memory adapters for unit tests."""

import hashlib
import math
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from erp_ask.container import Repositories
from erp_ask.domain.models import BudgetSettings, LlmCall, SessionRecord, User, UserCredentials
from erp_ask.domain.usage import (
    CallFilter,
    CallRow,
    DaySpend,
    ModelSpend,
    StepSpend,
    TimeRange,
    UsageTotals,
)
from tests.fake_questions import MemoryQuestions


class FakeClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


class MemoryUsers:
    def __init__(self) -> None:
        self.rows: dict[str, UserCredentials] = {}
        self.cutoffs: list[datetime] = []

    async def get(self, user_id: UUID) -> User | None:
        return next((c.user for c in self.rows.values() if c.user.id == user_id), None)

    async def get_credentials(self, username: str) -> UserCredentials | None:
        return self.rows.get(username)

    async def add(self, user: User, password_hash: str) -> None:
        self.rows[user.username] = UserCredentials(user, password_hash)

    async def update(self, user: User, password_hash: str) -> None:
        self.rows[user.username] = UserCredentials(user, password_hash)

    async def delete_guests_before(self, cutoff: datetime) -> int:
        self.cutoffs.append(cutoff)
        return 0


class MemorySessions:
    def __init__(self) -> None:
        self.rows: dict[UUID, SessionRecord] = {}

    async def add(self, session: SessionRecord) -> None:
        self.rows[session.id] = session

    async def get(self, session_id: UUID) -> SessionRecord | None:
        return self.rows.get(session_id)

    async def revoke(self, session_id: UUID, at: datetime) -> None:
        self.rows[session_id] = replace(self.rows[session_id], revoked_at=at)


class MemoryBudget:
    def __init__(self) -> None:
        self.value: BudgetSettings | None = None

    async def get(self) -> BudgetSettings | None:
        return self.value

    async def save(self, budget: BudgetSettings) -> None:
        self.value = budget


class MemoryLlmCalls:
    def __init__(self) -> None:
        self.rows: list[LlmCall] = []

    async def add(self, call: LlmCall) -> None:
        self.rows.append(call)

    async def total_cost_since(self, since: datetime) -> Decimal:
        return sum((c.cost_inr for c in self.rows if c.at >= since), Decimal(0))

    async def for_question(self, question_id: UUID) -> tuple[float, int, int]:
        mine = [c for c in self.rows if c.question_id == question_id]
        cost = float(sum((c.cost_inr for c in mine), Decimal(0)))
        return cost, sum(c.prompt_tokens for c in mine), sum(c.completion_tokens for c in mine)

    async def for_index_job(self, job_id: UUID) -> float:
        return float(sum((c.cost_inr for c in self.rows if c.index_job_id == job_id), Decimal(0)))


class MemoryUsageQueries:
    """Python versions of the SQL aggregates, over MemoryLlmCalls.rows (id = position + 1)."""

    def __init__(self, calls: MemoryLlmCalls) -> None:
        self._calls = calls

    def _in(self, window: TimeRange) -> list[LlmCall]:
        return [c for c in self._calls.rows if window.start <= c.at < window.end]

    async def totals(self, window: TimeRange) -> UsageTotals:
        rows = self._in(window)
        q = [c for c in rows if c.question_id]
        return UsageTotals(
            total_inr=sum((c.cost_inr for c in rows), Decimal(0)),
            calls=len(rows),
            prompt_tokens=sum(c.prompt_tokens for c in rows),
            completion_tokens=sum(c.completion_tokens for c in rows),
            estimated_calls=sum(c.tokens_estimated for c in rows),
            questions=len({c.question_id for c in q}),
            question_cost_inr=sum((c.cost_inr for c in q), Decimal(0)),
        )

    async def daily(self, window: TimeRange) -> list[DaySpend]:
        days: dict[date, list[LlmCall]] = {}
        for c in self._in(window):
            days.setdefault(c.at.date(), []).append(c)
        return [
            DaySpend(d, sum((c.cost_inr for c in cs), Decimal(0)), len(cs))
            for d, cs in sorted(days.items())
        ]

    async def by_model(self, window: TimeRange) -> list[ModelSpend]:
        return []

    async def by_step(self, window: TimeRange) -> list[StepSpend]:
        return []

    async def calls(self, query: CallFilter) -> list[CallRow]:
        rows = [
            CallRow(
                id=i,
                at=c.at,
                model=c.model,
                step=c.step,
                question_id=c.question_id,
                prompt_tokens=c.prompt_tokens,
                completion_tokens=c.completion_tokens,
                cached_tokens=c.cached_tokens,
                reasoning_tokens=c.reasoning_tokens,
                tokens_estimated=c.tokens_estimated,
                cost_inr=c.cost_inr,
                latency_ms=c.latency_ms,
                prompt_version=c.prompt_version,
            )
            for i, c in enumerate(self._calls.rows, start=1)
        ]
        rows = [r for r in reversed(rows) if query.before_id is None or r.id < query.before_id]
        return rows[: query.limit]


def memory_repositories() -> Repositories:
    calls = MemoryLlmCalls()
    return Repositories(
        users=MemoryUsers(),
        sessions=MemorySessions(),
        budget=MemoryBudget(),
        llm_calls=calls,
        usage=MemoryUsageQueries(calls),
        questions=MemoryQuestions(),
    )


class HashEmbedder:
    """Deterministic bag-of-words vectors: shared words -> similar vectors. No model needed."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._one(text) for text in texts]

    def _one(self, text: str) -> list[float]:
        vector = [0.0] * 64
        for word in text.lower().replace("_", " ").split():
            vector[int(hashlib.md5(word.rstrip("s").encode()).hexdigest(), 16) % 64] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]
