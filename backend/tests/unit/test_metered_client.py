from datetime import date
from decimal import Decimal

import pytest

from erp_ask.domain.errors import BudgetExceededError
from erp_ask.domain.models import BudgetSettings
from erp_ask.llm.budget import BudgetGuard
from erp_ask.llm.client import ChatMessage, ChatRequest, ChatResponse, Usage
from erp_ask.llm.metered import MeteredLLMClient
from erp_ask.llm.pricing import Price, PriceBook
from tests.fakes import FakeClock, MemoryBudget, MemoryLlmCalls

PRICES = PriceBook(
    {"m": [Price(valid_from=date(2026, 1, 1), input=Decimal(10), output=Decimal(20))]}
)
REQUEST = ChatRequest(
    step="summarize", model="m", messages=(ChatMessage("user", "x" * 400),), prompt_version="3"
)


class FixedLLM:
    def __init__(self, usage: Usage | None) -> None:
        self.usage = usage
        self.calls = 0

    async def chat(self, request: ChatRequest) -> ChatResponse:
        self.calls += 1
        return ChatResponse(content="y" * 40, model=request.model, usage=self.usage)


def metered(llm: FixedLLM, budget: MemoryBudget, calls: MemoryLlmCalls) -> MeteredLLMClient:
    clock = FakeClock()
    return MeteredLLMClient(llm, PRICES, calls, BudgetGuard(budget, calls, clock), clock)


async def test_reported_usage_is_priced_and_stored() -> None:
    calls = MemoryLlmCalls()
    usage = Usage(prompt_tokens=1_000, completion_tokens=500, reasoning_tokens=200)
    await metered(FixedLLM(usage), MemoryBudget(), calls).chat(REQUEST)
    (row,) = calls.rows
    assert (row.step, row.model, row.prompt_version) == ("summarize", "m", "3")
    assert row.cost_inr == Decimal("0.020000")  # 1000 x 10 + 500 x 20 per 1M
    assert row.reasoning_tokens == 200 and row.tokens_estimated is False


async def test_missing_usage_is_estimated_and_flagged() -> None:
    calls = MemoryLlmCalls()
    await metered(FixedLLM(None), MemoryBudget(), calls).chat(REQUEST)
    (row,) = calls.rows
    assert row.tokens_estimated is True
    assert row.prompt_tokens == 104 and row.completion_tokens == 10  # ~4 chars per token


async def test_hard_stop_blocks_the_call_once_budget_is_spent() -> None:
    budget, calls = MemoryBudget(), MemoryLlmCalls()
    await budget.save(BudgetSettings(monthly_inr=Decimal("0.01"), hard_stop=True))
    llm = FixedLLM(Usage(prompt_tokens=1_000, completion_tokens=500))
    client = metered(llm, budget, calls)
    await client.chat(REQUEST)  # spends 0.02, over the 0.01 budget
    with pytest.raises(BudgetExceededError):
        await client.chat(REQUEST)
    assert llm.calls == 1
