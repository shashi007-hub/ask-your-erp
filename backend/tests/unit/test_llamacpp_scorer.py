import json

import httpx

from erp_ask.local_models.llamacpp_scorer import LlamaCppScorer


def test_scores_come_back_in_document_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert request.url.path == "/rerank" and body["query"] == "q"
        results = [{"index": 1, "relevance_score": 2.5}, {"index": 0, "relevance_score": -1.0}]
        return httpx.Response(200, json={"results": results})

    scorer = LlamaCppScorer("http://gpu:8090/", httpx.MockTransport(handler))

    assert scorer("q", ["a", "b"]) == [-1.0, 2.5]
