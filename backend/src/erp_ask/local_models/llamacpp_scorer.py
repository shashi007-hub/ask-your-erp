"""Cross-encoder scores from a llama.cpp `/rerank` server (eval only: bge on the Mac GPU).

Docker on macOS cannot reach the Apple GPU, so `make reranker-gpu` runs llama-server natively
and the backend container calls it through host.docker.internal. ~15x faster than CPU bge.
"""

import httpx

TIMEOUT_S = 120.0


class LlamaCppScorer:
    def __init__(self, base_url: str, transport: httpx.BaseTransport | None = None) -> None:
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"), timeout=TIMEOUT_S, transport=transport
        )

    def __call__(self, question: str, texts: list[str]) -> list[float]:
        response = self._client.post("/rerank", json={"query": question, "documents": texts})
        response.raise_for_status()
        scores = [0.0] * len(texts)
        for item in response.json()["results"]:
            scores[int(item["index"])] = float(item["relevance_score"])
        return scores
