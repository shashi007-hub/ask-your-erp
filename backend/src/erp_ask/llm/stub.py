"""Deterministic LLM for tests and e2e (LLM_PROVIDER=stub).

Two ways to script it:
- exact: a response for one exact prompt (hash of the messages), for unit tests;
- rules: (step, text the last user message contains) -> response, loaded from
  config/stub_llm.yaml for e2e, where prompts include retrieved tables and are not stable.
Unknown prompts fail loudly so a test never passes on an answer nobody wrote.
Usage is not reported, so metering estimates it.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import yaml

from erp_ask.domain.errors import LlmUnavailableError
from erp_ask.llm.client import ChatMessage, ChatRequest, ChatResponse


def prompt_key(messages: tuple[ChatMessage, ...]) -> str:
    payload = json.dumps([[m.role, m.content] for m in messages], ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class StubRule:
    step: str
    contains: str
    content: str


def load_stub_rules(path: Path) -> list[StubRule]:
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [StubRule(**rule) for rule in data.get("rules", [])]


class StubLLMClient:
    def __init__(
        self, responses: dict[str, str] | None = None, rules: list[StubRule] | None = None
    ) -> None:
        self._responses = dict(responses or {})
        self._rules = list(rules or [])

    def add(self, messages: tuple[ChatMessage, ...], content: str) -> None:
        self._responses[prompt_key(messages)] = content

    def add_rule(self, step: str, contains: str, content: str) -> None:
        self._rules.append(StubRule(step, contains, content))

    async def chat(self, request: ChatRequest) -> ChatResponse:
        content = self._lookup(request)
        return ChatResponse(content=content, model=request.model, finish_reason="stop")

    def _lookup(self, request: ChatRequest) -> str:
        key = prompt_key(request.messages)
        if key in self._responses:
            return self._responses[key]
        user = next((m.content for m in reversed(request.messages) if m.role == "user"), "")
        step = request.step.removesuffix("_escalation")
        for rule in self._rules:
            if rule.step == step and rule.contains.lower() in user.lower():
                return rule.content
        raise LlmUnavailableError(f"Stub LLM has no response for prompt {key} ({request.step}).")
