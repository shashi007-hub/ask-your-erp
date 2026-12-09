"""bge-reranker-v2-m3 cross-encoder: local CPU (optional `local-models` extra, loaded on first use)
or, for evals, a llama.cpp server on the host GPU (`scorer`)."""

import asyncio
from collections.abc import Callable, Sequence
from threading import Lock
from typing import TYPE_CHECKING
from uuid import UUID

import structlog

from erp_ask.domain.cards import ScoredCard
from erp_ask.local_models.score_cache import ScoreCache

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder

log = structlog.get_logger()
CARD_CHARS = 1200  # header, description and the most telling columns fit in 512 tokens
Scorer = Callable[[str, list[str]], list[float]]


class BgeReranker:
    def __init__(
        self, model_name: str, cache: ScoreCache | None = None, scorer: Scorer | None = None
    ) -> None:
        # Q8 llama.cpp scores differ slightly from torch ones: keep their cache entries apart.
        self._model_name = model_name if scorer is None else f"{model_name}@llamacpp"
        self._cache = cache
        self._scorer = scorer
        self._model: CrossEncoder | None = None
        self._lock = Lock()

    async def rerank(
        self, question: str, candidates: Sequence[ScoredCard], top_k: int, question_id: UUID | None
    ) -> list[ScoredCard]:
        if not candidates:
            return []
        scores = await asyncio.to_thread(self._score, question, [c.card.text for c in candidates])
        ranked = sorted(zip(candidates, scores, strict=True), key=lambda pair: -pair[1])
        return [ScoredCard(c.card, float(s)) for c, s in ranked[:top_k]]

    def _score(self, question: str, texts: list[str]) -> list[float]:
        shown = [text[:CARD_CHARS] for text in texts]
        if self._cache is None:
            return self._predict(question, shown)
        keys = [ScoreCache.key(self._model_name, question, t) for t in shown]
        missing = [i for i, k in enumerate(keys) if self._cache.get(k) is None]
        if missing:
            fresh = self._predict(question, [shown[i] for i in missing])
            self._cache.put_many({keys[i]: s for i, s in zip(missing, fresh, strict=True)})
        return [self._cache.get(k) or 0.0 for k in keys]

    def _predict(self, question: str, texts: list[str]) -> list[float]:
        if self._scorer is not None:
            return self._scorer(question, texts)
        pairs = [(question, text) for text in texts]
        return [float(s) for s in self._load().predict(pairs, batch_size=16)]

    def _load(self) -> "CrossEncoder":
        with self._lock:
            if self._model is None:
                from sentence_transformers import CrossEncoder  # heavy import, lazy

                log.info("reranker_loading", model=self._model_name)
                self._model = CrossEncoder(self._model_name, max_length=512, device="cpu")
            return self._model
