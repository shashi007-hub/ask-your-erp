"""Disk cache of cross-encoder scores, keyed by (model, question, card text).

Scores are deterministic, so eval runs 2-3 and later ablation rows reuse run 1's scores instead of
spending ~1 min of CPU per question again. Opt-in (RERANK_CACHE); a changed card text is a new key.
"""

import hashlib
import json
import os
from pathlib import Path


class ScoreCache:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._scores: dict[str, float] = (
            json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        )

    @staticmethod
    def key(model: str, question: str, text: str) -> str:
        return hashlib.sha256(f"{model}\0{question}\0{text}".encode()).hexdigest()

    def get(self, key: str) -> float | None:
        return self._scores.get(key)

    def put_many(self, scores: dict[str, float]) -> None:
        self._scores.update(scores)
        tmp = self._path.with_suffix(".tmp")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(self._scores), encoding="utf-8")
        os.replace(tmp, self._path)
