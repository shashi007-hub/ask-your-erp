"""Decorator around any LLMClient: checks the budget, then prices and stores every call.

Outermost in the chain: Metered -> (Caching, later) -> Retrying -> Sarvam | Stub.
"""

import time

import structlog

from erp_ask.domain.models import LlmCall
from erp_ask.domain.ports import Clock, LlmCallRepository
from erp_ask.llm.budget import BudgetGuard
from erp_ask.llm.client import ChatRequest, ChatResponse, LLMClient
from erp_ask.llm.pricing import PriceBook
from erp_ask.llm.tokens import estimate_usage

log = structlog.get_logger(__name__)


class MeteredLLMClient:
    def __init__(
        self,
        inner: LLMClient,
        prices: PriceBook,
        calls: LlmCallRepository,
        budget: BudgetGuard,
        clock: Clock,
    ) -> None:
        self._inner = inner
        self._prices = prices
        self._calls = calls
        self._budget = budget
        self._clock = clock

    async def chat(self, request: ChatRequest) -> ChatResponse:
        await self._budget.ensure_available()
        started = time.perf_counter()
        response = await self._inner.chat(request)
        latency_ms = round((time.perf_counter() - started) * 1000)
        usage = response.usage or estimate_usage(request, response.content)
        at = self._clock.now()
        call = LlmCall(
            step=request.step,
            model=request.model,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            cached_tokens=usage.cached_tokens,
            reasoning_tokens=usage.reasoning_tokens,
            tokens_estimated=usage.estimated,
            cost_inr=self._prices.cost_inr(request.model, usage, at.date()),
            latency_ms=latency_ms,
            at=at,
            prompt_version=request.prompt_version,
            question_id=request.question_id,
            index_job_id=request.index_job_id,
        )
        await self._calls.add(call)
        log.info(
            "llm_call",
            step=call.step,
            model=call.model,
            prompt_tokens=call.prompt_tokens,
            completion_tokens=call.completion_tokens,
            estimated=call.tokens_estimated,
            cost_inr=str(call.cost_inr),
            latency_ms=latency_ms,
        )
        return response
