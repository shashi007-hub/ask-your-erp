"""In-memory sliding-window rate limiter. Fine for one backend process (P0 decision)."""

from collections import defaultdict, deque
from datetime import timedelta

from erp_ask.domain.errors import RateLimitedError
from erp_ask.domain.ports import Clock


class RateLimiter:
    def __init__(self, limit: int, window: timedelta, clock: Clock) -> None:
        self._limit = limit
        self._window = window
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def hit(self, key: str) -> None:
        """Record one attempt for `key`; raise RateLimitedError if over the limit."""
        now = self._clock.now().timestamp()
        hits = self._hits[key]
        while hits and hits[0] <= now - self._window.total_seconds():
            hits.popleft()
        if len(hits) >= self._limit:
            raise RateLimitedError("Too many attempts. Try again in a minute.")
        hits.append(now)
