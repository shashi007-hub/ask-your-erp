"""BM25 over card texts, in memory (a few hundred cards: microseconds per query)."""

import math
import re
from collections import Counter
from collections.abc import Sequence

from erp_ask.domain.cards import Card, ScoredCard

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "many",
        "much",
        "of",
        "on",
        "or",
        "our",
        "per",
        "show",
        "the",
        "their",
        "them",
        "there",
        "these",
        "this",
        "to",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "with",
        "list",
        "give",
        "me",
        "all",
        "each",
        "any",
    ]
)
_WORD = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    """Lower-case words; `sale_order` -> sale, order; plural -s dropped (orders -> order)."""
    words = _WORD.findall(text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in words if w not in STOPWORDS]  # fmt: skip


class Bm25Index:
    def __init__(self, cards: Sequence[Card], k1: float = 1.2, b: float = 0.75) -> None:
        self._cards = list(cards)
        self._docs = [Counter(tokens(c.text)) for c in self._cards]
        self._lengths = [sum(d.values()) for d in self._docs]
        self._avg = sum(self._lengths) / max(1, len(self._lengths))
        df: Counter[str] = Counter()
        for doc in self._docs:
            df.update(doc.keys())
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self._k1, self._b = k1, b

    def search(self, query: str, k: int) -> list[ScoredCard]:
        terms = set(tokens(query))
        scored = []
        for card, doc, length in zip(self._cards, self._docs, self._lengths, strict=True):
            score = sum(self._term(doc[t], length, t) for t in terms if t in doc)
            if score > 0:
                scored.append(ScoredCard(card, score))
        return sorted(scored, key=lambda s: -s.score)[:k]

    def _term(self, freq: int, length: int, term: str) -> float:
        norm = (
            freq * (self._k1 + 1) / (freq + self._k1 * (1 - self._b + self._b * length / self._avg))
        )
        return self._idf[term] * norm
