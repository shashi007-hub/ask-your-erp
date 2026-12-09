"""LLM request/response types and the LLMClient port. Every client (Sarvam, stub,
and the metering/retry decorators around them) speaks exactly this interface."""

from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

Role = Literal["system", "user", "assistant"]
ReasoningEffort = Literal["none", "low", "medium", "high", "max"]


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str


@dataclass(frozen=True)
class ChatRequest:
    """One chat call. `step` and the ids are for metering; the rest goes to the model."""

    step: str
    model: str
    messages: tuple[ChatMessage, ...]
    temperature: float = 0.0
    max_tokens: int = 800
    reasoning_effort: ReasoningEffort | None = None
    prompt_version: str | None = None
    question_id: UUID | None = None
    index_job_id: UUID | None = None


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int
    completion_tokens: int  # includes reasoning tokens
    cached_tokens: int = 0  # part of prompt_tokens, billed at the cached rate
    reasoning_tokens: int = 0
    estimated: bool = False


@dataclass(frozen=True)
class ChatResponse:
    content: str
    model: str
    usage: Usage | None = None  # None when the provider did not report it
    finish_reason: str | None = None


class LLMClient(Protocol):
    async def chat(self, request: ChatRequest) -> ChatResponse: ...
