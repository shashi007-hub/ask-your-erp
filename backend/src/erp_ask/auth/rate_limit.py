"""In-memory sliding-window rate limiter. Fine for one backend process (P0 decision)."""

from collections import deque
from datetime import timedelta

from erp_ask.domain.errors import RateLimitedError
from erp_ask.domain.ports import Clock

SWEEP_AT_KEYS = 10_000  # public traffic brings endless new IPs: forget the ones that went quiet


class RateLimiter:
    def __init__(
        self,
        limit: int,
        window: timedelta,
        clock: Clock,
        message: str = "Too many attempts. Try again in a minute.",
    ) -> None:
        self._limit = limit
        self._window_s = window.total_seconds()
        self._clock = clock
        self._message = message
        self._hits: dict[str, deque[float]] = {}

    def hit(self, key: str) -> None:
        """Record one attempt for `key`; raise RateLimitedError if over the limit."""
        now = self._clock.now().timestamp()
        if len(self._hits) >= SWEEP_AT_KEYS:
            self._sweep(now)
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - self._window_s:
            hits.popleft()
        if len(hits) >= self._limit:
            raise RateLimitedError(self._message)
        hits.append(now)

    def _sweep(self, now: float) -> None:
        cutoff = now - self._window_s
        self._hits = {k: h for k, h in self._hits.items() if h and h[-1] > cutoff}
