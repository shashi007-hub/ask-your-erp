"""Refuses before any SQL is written when retrieval found nothing that clearly matches.

Only meaningful with a calibrated score (the bge reranker gives 0..1 relevance); fused or BM25
scores have no fixed scale, so the gate is configured per pipeline and off by default.
"""

from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage


class ConfidenceGate:
    stage: Stage = "retrieving"

    def __init__(self, min_score: float) -> None:
        self._min_score = min_score

    async def run(self, ctx: QuestionContext) -> None:
        best = max((t.score for t in ctx.tables if t.reason != "bridge"), default=0.0)
        if best < self._min_score:
            ctx.refusal = (
                "This does not seem to be recorded in the ERP: no table matched the question "
                f"closely enough (best match {best:.2f})."
            )
