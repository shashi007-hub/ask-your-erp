"""Sarvam adapter: POST {base_url}/chat/completions (OpenAI-compatible body).

Shape confirmed with the Sarvam API reference on 2026-12-07:
- auth header `api-subscription-key` (bad keys come back as 403, not 401)
- usage: prompt_tokens, completion_tokens, prompt_tokens_details.cached_tokens,
  completion_tokens_details.reasoning_tokens
- 402 = credits exhausted; 429 = rate limited; 502/503 = model failed / overloaded
"""

from typing import Any

import httpx
import structlog

from erp_ask.domain.errors import LlmTransientError, LlmUnavailableError
from erp_ask.llm.client import ChatRequest, ChatResponse, Usage

log = structlog.get_logger(__name__)
TRANSIENT = {429, 502, 503, 504}


def _body(request: ChatRequest) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": request.model,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
    }
    if request.reasoning_effort is not None:
        body["reasoning_effort"] = request.reasoning_effort
    return body


def _usage(data: dict[str, Any]) -> Usage | None:
    usage = data.get("usage")
    if not usage:
        return None
    return Usage(
        prompt_tokens=int(usage.get("prompt_tokens", 0)),
        completion_tokens=int(usage.get("completion_tokens", 0)),
        cached_tokens=int((usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)),
        reasoning_tokens=int(
            (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
        ),
    )


class SarvamClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, api_key: str) -> None:
        self._http = http
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"api-subscription-key": api_key}

    async def chat(self, request: ChatRequest) -> ChatResponse:
        try:
            res = await self._http.post(self._url, json=_body(request), headers=self._headers)
        except httpx.TransportError as exc:
            raise LlmTransientError(f"Could not reach Sarvam: {type(exc).__name__}") from exc
        if res.status_code != 200:
            self._raise_for(res, request.model)
        data = res.json()
        choice = data["choices"][0]
        return ChatResponse(
            content=choice["message"].get("content") or "",
            model=data.get("model", request.model),
            usage=_usage(data),
            finish_reason=choice.get("finish_reason"),
        )

    @staticmethod
    def _raise_for(res: httpx.Response, model: str) -> None:
        # Log status only; error bodies can echo the request.
        log.warning("sarvam_error", status=res.status_code, model=model)
        if res.status_code in TRANSIENT:
            raise LlmTransientError(f"Sarvam is busy (HTTP {res.status_code}).")
        if res.status_code == 402:
            raise LlmUnavailableError("Sarvam credits are exhausted.")
        if res.status_code in (401, 403):
            raise LlmUnavailableError("Sarvam rejected the API key.")
        raise LlmUnavailableError(f"Sarvam request failed (HTTP {res.status_code}).")
