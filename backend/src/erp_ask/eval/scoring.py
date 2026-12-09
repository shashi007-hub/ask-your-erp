"""Scores one pipeline run of one question against its gold answer."""

from dataclasses import dataclass, field

from erp_ask.domain.results import Row
from erp_ask.eval.normalize import results_match
from erp_ask.eval.suite import EvalQuestion
from erp_ask.pipeline.context import QuestionContext

RECALL_AT = (5, 10, 20)


@dataclass(frozen=True)
class QuestionScore:
    id: str
    split: str
    domain: str
    answerable: bool
    status: str  # answered | refused | failed
    correct: bool  # EX for answerable questions; correct refusal for unanswerable ones
    valid_sql: bool
    recall: dict[str, float] = field(default_factory=dict)  # "5" / "10" / "20" / "all"
    complete_set: bool = False
    context_tables: int = 0
    context_tokens: int = 0
    cost_inr: float = 0.0
    latency_ms: int = 0
    failure: str | None = None
    sql: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class RunFacts:
    status: str
    error: str | None
    cost_inr: float
    latency_ms: int


def score(
    q: EvalQuestion, ctx: QuestionContext, facts: RunFacts, gold: list[Row] | None
) -> QuestionScore:
    ranked = [s.table.name for s in ctx.tables]
    recall = {str(k): _recall(q.gold_tables, ranked[:k]) for k in RECALL_AT}
    recall["all"] = _recall(q.gold_tables, ranked)
    executed = ctx.result is not None
    if q.answerable:
        rows = list(ctx.result.rows) if ctx.result else []
        correct = executed and gold is not None and results_match(gold, rows, q.order_matters)
    else:
        correct = facts.status == "refused"
    return QuestionScore(
        id=q.id, split=q.split, domain=q.domain, answerable=q.answerable, status=facts.status,
        correct=correct, valid_sql=executed, recall=recall,
        complete_set=recall["all"] == 1.0,
        context_tables=len(ranked),
        context_tokens=sum(len(s.as_prompt()) for s in ctx.tables) // 4,
        cost_inr=facts.cost_inr, latency_ms=facts.latency_ms,
        failure=None if correct else _failure(q, ctx, facts, recall["all"]),
        sql=ctx.validated.sql if ctx.validated else ctx.sql, error=facts.error,
    )  # fmt: skip


def _recall(gold: tuple[str, ...], retrieved: list[str]) -> float:
    if not gold:
        return 1.0
    return len(set(gold) & set(retrieved)) / len(set(gold))


def _failure(q: EvalQuestion, ctx: QuestionContext, facts: RunFacts, recall: float) -> str:
    """Heuristic class (docs/07): retrieval_miss | join_error | filter_error | other, + refusals."""
    if not q.answerable:
        return "false_answer"
    if recall < 1.0:
        return "retrieval_miss"  # includes refusals caused by a missing table
    if facts.status == "refused":
        return "wrong_refusal"
    used = set(ctx.validated.tables) if ctx.validated else set()
    if ctx.result is None:
        return "other"  # invalid SQL or execution error with every gold table available
    if used != set(q.gold_tables):
        return "join_error"
    return "filter_error"
