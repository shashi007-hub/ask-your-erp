"""QuestionContext: the one mutable object steps read and write while answering a question."""

from dataclasses import dataclass, field
from uuid import UUID

from erp_ask.domain.cards import Card
from erp_ask.domain.results import ResultSet
from erp_ask.domain.schema import ScoredTable
from erp_ask.indexing.join_graph import JoinEdge
from erp_ask.sql.sanity import SanityReport
from erp_ask.sql.validator import ValidatedSql


@dataclass
class QuestionContext:
    question_id: UUID
    question: str
    tables: list[ScoredTable] = field(default_factory=list)
    joins: list[JoinEdge] = field(default_factory=list)  # exact conditions for the prompt (P3)
    rules: list[Card] = field(default_factory=list)  # glossary cards that match the question
    examples: list[Card] = field(default_factory=list)  # verified question -> SQL examples
    attempt: int = 1
    hint: str | None = None  # why the previous attempt failed, fed back to the SQL writer
    previous_sql: str | None = None
    sql: str | None = None  # what the model wrote this attempt
    refusal: str | None = None  # the model says the schema cannot answer the question
    validated: ValidatedSql | None = None
    result: ResultSet | None = None
    sanity: SanityReport | None = None
    summary: str | None = None
    assumptions: list[str] = field(default_factory=list)

    def start_retry(self, reason: str) -> None:
        self.previous_sql, self.hint = self.sql, reason
        self.attempt += 1
        self.sql = self.validated = self.result = self.sanity = None
