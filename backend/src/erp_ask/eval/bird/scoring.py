"""BIRD scoring. Strict = BIRD's official EX: set(predicted rows) == set(gold rows), columns in
order, row order ignored. Lenient = our rule (eval/normalize.py): extra columns allowed."""

from collections.abc import Sequence
from dataclasses import dataclass

from erp_ask.eval.normalize import normalize_cell, results_match

Rows = Sequence[Sequence[object]]


def strict_match(gold: Rows, pred: Rows) -> bool:
    """Cells are normalised the same way as our scorer (floats to 4 dp), so 0.30000001 == 0.3."""

    def as_set(rows: Rows) -> set[str]:
        return {repr(tuple(normalize_cell(c) for c in row)) for row in rows}

    return as_set(gold) == as_set(pred)


def lenient_match(gold: Rows, pred: Rows) -> bool:
    return results_match(gold, pred, ordered=False)


@dataclass(frozen=True)
class BirdScore:
    id: int
    db_id: str
    difficulty: str
    config: str
    hints: bool
    status: str  # answered | refused | failed
    strict: bool
    lenient: bool
    valid_sql: bool
    complete_set: bool  # every gold table reached the SQL writer's prompt
    context_tables: int
    attempts: int
    cost_inr: float
    latency_ms: int
    sql: str | None
    error: str | None
    error_code: str | None = None  # llm_unavailable = provider down / rate limited: not saved

    @property
    def provider_failed(self) -> bool:
        """The LLM provider, not the system, failed this question: rerun it, don't score it."""
        return self.error_code == "llm_unavailable"
