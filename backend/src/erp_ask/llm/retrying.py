"""Decorator: retries transient provider errors with exponential backoff."""

import asyncio
from collections.abc import Awaitable, Callable

import structlog

from erp_ask.domain.errors import LlmTransientError
from erp_ask.llm.client import ChatRequest, ChatResponse, LLMClient

log = structlog.get_logger(__name__)


class RetryingLLMClient:
    def __init__(
        self,
        inner: LLMClient,
        attempts: int = 3,
        base_delay_s: float = 1.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._inner = inner
        self._attempts = attempts
        self._base_delay_s = base_delay_s
        self._sleep = sleep

    async def chat(self, request: ChatRequest) -> ChatResponse:
        for attempt in range(1, self._attempts + 1):
            try:
                return await self._inner.chat(request)
            except LlmTransientError:
                if attempt == self._attempts:
                    raise
                delay = self._base_delay_s * 2 ** (attempt - 1)
                log.info("llm_retry", step=request.step, attempt=attempt, delay_s=delay)
                await self._sleep(delay)
        raise AssertionError("unreachable")
