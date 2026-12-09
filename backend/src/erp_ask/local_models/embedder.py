"""bge-m3 via sentence-transformers (optional `local-models` extra). Loaded once, on first use."""

from collections.abc import Sequence
from threading import Lock
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

log = structlog.get_logger()


class BgeEmbedder:
    def __init__(self, model_name: str) -> None:
        self._model_name = model_name
        self._model: SentenceTransformer | None = None
        self._lock = Lock()

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self._load().encode(list(texts), normalize_embeddings=True, batch_size=32)
        return [list(map(float, v)) for v in vectors]

    def _load(self) -> "SentenceTransformer":
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer  # heavy import, lazy

                log.info("embedder_loading", model=self._model_name)
                self._model = SentenceTransformer(self._model_name, device="cpu")
            return self._model
