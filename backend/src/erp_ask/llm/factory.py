"""Builds the LLM decorator chain: Metered -> Retrying -> Sarvam | Stub."""

import httpx

from erp_ask.domain.ports import BudgetRepository, Clock, LlmCallRepository
from erp_ask.llm.budget import BudgetGuard
from erp_ask.llm.client import LLMClient
from erp_ask.llm.metered import MeteredLLMClient
from erp_ask.llm.pricing import PriceBook
from erp_ask.llm.retrying import RetryingLLMClient
from erp_ask.llm.sarvam import SarvamClient
from erp_ask.llm.stub import StubLLMClient, load_stub_rules
from erp_ask.settings import Settings

LLM_TIMEOUT = httpx.Timeout(60.0, connect=10.0)


def provider_client(settings: Settings, http: httpx.AsyncClient) -> LLMClient:
    if settings.llm_provider == "stub":
        return StubLLMClient(rules=load_stub_rules(settings.stub_llm_rules))
    key = settings.sarvam_api_key.get_secret_value()
    if not key:
        raise ValueError("LLM_PROVIDER=sarvam needs SARVAM_API_KEY in .env")
    # Sarvam's 429s come in bursts: back off 2, 4, 8, 16 s before giving up.
    sarvam = SarvamClient(http, settings.sarvam_base_url, key)
    return RetryingLLMClient(sarvam, attempts=5, base_delay_s=2.0)


def metered_client(
    inner: LLMClient,
    settings: Settings,
    calls: LlmCallRepository,
    budget: BudgetRepository,
    clock: Clock,
) -> MeteredLLMClient:
    return MeteredLLMClient(
        inner,
        PriceBook.load(settings.pricing_config),
        calls,
        BudgetGuard(budget, calls, clock, settings.daily_budget_inr),
        clock,
    )
