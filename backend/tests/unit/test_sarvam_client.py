"""SarvamClient against a fake HTTP transport — no network, no API key."""

import json

import httpx
import pytest

from erp_ask.domain.errors import LlmTransientError, LlmUnavailableError
from erp_ask.llm.client import ChatMessage, ChatRequest
from erp_ask.llm.retrying import RetryingLLMClient
from erp_ask.llm.sarvam import SarvamClient

REQUEST = ChatRequest(
    step="generate_sql",
    model="deepseekv4.1-flash-1017",
    messages=(ChatMessage("user", "Reply with only: SELECT 1;"),),
    max_tokens=50,
    reasoning_effort="none",
)
OK_BODY = {
    "model": "deepseekv4.1-flash-1017",
    "choices": [
        {"message": {"role": "assistant", "content": "SELECT 1;"}, "finish_reason": "stop"}
    ],
    "usage": {
        "prompt_tokens": 12,
        "completion_tokens": 5,
        "prompt_tokens_details": {"cached_tokens": 2},
        "completion_tokens_details": {"reasoning_tokens": 0},
    },
}


def client_with(responses: list[httpx.Response], seen: list[httpx.Request]) -> SarvamClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return responses.pop(0)

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return SarvamClient(http, "https://api.sarvam.ai/v2/", "test-key")


async def test_sends_sarvam_request_and_parses_usage() -> None:
    seen: list[httpx.Request] = []
    response = await client_with([httpx.Response(200, json=OK_BODY)], seen).chat(REQUEST)

    sent = seen[0]
    assert str(sent.url) == "https://api.sarvam.ai/v2/chat/completions"
    assert sent.headers["api-subscription-key"] == "test-key"
    body = json.loads(sent.content)
    assert body["reasoning_effort"] == "none" and body["max_tokens"] == 50
    assert response.content == "SELECT 1;"
    assert response.usage is not None
    assert (response.usage.prompt_tokens, response.usage.cached_tokens) == (12, 2)


async def test_out_of_credits_is_not_retryable() -> None:
    sarvam = client_with([httpx.Response(402, json={})], [])
    with pytest.raises(LlmUnavailableError) as err:
        await sarvam.chat(REQUEST)
    assert not isinstance(err.value, LlmTransientError)


async def test_rate_limit_is_retried_then_succeeds() -> None:
    seen: list[httpx.Request] = []
    responses = [httpx.Response(429, json={}), httpx.Response(200, json=OK_BODY)]
    delays: list[float] = []

    async def no_sleep(seconds: float) -> None:
        delays.append(seconds)

    client = RetryingLLMClient(client_with(responses, seen), sleep=no_sleep)
    assert (await client.chat(REQUEST)).content == "SELECT 1;"
    assert len(seen) == 2 and delays == [1.0]
