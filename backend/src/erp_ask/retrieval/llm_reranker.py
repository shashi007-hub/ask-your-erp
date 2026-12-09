"""LLM reranker (rerank_llm role): the model picks and orders tables from the candidates.

Comparison point for the local bge cross-encoder. Unknown names are ignored; if the reply is
unusable the candidates keep their fused order.
"""

from collections.abc import Sequence
from uuid import UUID

from erp_ask.domain.cards import ScoredCard
from erp_ask.llm.client import LLMClient
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.llm.prompt_loader import load_prompt
from erp_ask.llm.replies import parse_json_object

DESCRIPTION_CHARS = 160


class LlmReranker:
    def __init__(self, llm: LLMClient, models: ModelCatalog) -> None:
        self._llm = llm
        self._models = models
        self._prompt = load_prompt("rerank")

    async def rerank(
        self, question: str, candidates: Sequence[ScoredCard], top_k: int, question_id: UUID | None
    ) -> list[ScoredCard]:
        listing = "\n".join(
            f"{i}. {c.card.key}: {c.card.description[:DESCRIPTION_CHARS] or '-'}"
            for i, c in enumerate(candidates, start=1)
        )
        messages = self._prompt.render(question=question, candidates=listing, top_k=str(top_k))
        request = self._models.request("rerank_llm", messages, self._prompt.version, question_id)
        reply = await self._llm.chat(request)
        chosen = parse_json_object(reply.content).get("tables")
        by_key = {c.card.key: c for c in candidates}
        names = (
            [n for n in chosen if isinstance(n, str) and n in by_key]
            if isinstance(chosen, list)
            else []
        )
        if not names:
            return list(candidates[:top_k])
        unique = list(dict.fromkeys(names))[:top_k]
        return [
            ScoredCard(by_key[n].card, round(1.0 / rank, 4)) for rank, n in enumerate(unique, 1)
        ]
