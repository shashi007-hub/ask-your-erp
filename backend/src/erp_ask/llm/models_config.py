"""Loads config/models.yaml: role -> model settings. Code asks for a role, never a model id."""

from pathlib import Path
from uuid import UUID

import yaml
from pydantic import BaseModel

from erp_ask.llm.client import ChatMessage, ChatRequest, ReasoningEffort


class RoleSpec(BaseModel, frozen=True):
    model: str
    temperature: float = 0.0
    max_tokens: int = 800
    reasoning_effort: ReasoningEffort | None = None


class ModelCatalog(BaseModel, frozen=True):
    roles: dict[str, RoleSpec]
    escalate_on_retry: int | None = None  # `escalation.on_attempt`: the Nth *retry* escalates
    embedding_model: str = "BAAI/bge-m3"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"

    @classmethod
    def load(cls, path: Path) -> "ModelCatalog":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return cls(
            roles=data["roles"],
            escalate_on_retry=(data.get("escalation") or {}).get("on_attempt"),
            embedding_model=(data.get("local") or {}).get("embedding_model", "BAAI/bge-m3"),
            reranker_model=(data.get("local") or {}).get(
                "reranker_model", "BAAI/bge-reranker-v2-m3"
            ),
        )

    def sql_role(self, attempt: int) -> str:
        """generate_sql, or the escalation role from the configured retry on (attempt 1 = first)."""
        retry = attempt - 1
        if self.escalate_on_retry is not None and retry >= self.escalate_on_retry:
            return "generate_sql_escalation"
        return "generate_sql"

    def request(
        self,
        role: str,
        messages: tuple[ChatMessage, ...],
        prompt_version: str | None = None,
        question_id: UUID | None = None,
    ) -> ChatRequest:
        """Build a ChatRequest for `role`; `step` is the role name, for metering."""
        spec = self.roles[role]
        return ChatRequest(
            step=role,
            model=spec.model,
            messages=messages,
            temperature=spec.temperature,
            max_tokens=spec.max_tokens,
            reasoning_effort=spec.reasoning_effort,
            prompt_version=prompt_version,
            question_id=question_id,
        )
