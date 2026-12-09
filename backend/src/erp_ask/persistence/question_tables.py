"""Questions, their event log (for SSE replay) and user feedback. Same metadata as tables.py."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

from erp_ask.persistence.tables import metadata

questions = Table(
    "questions",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, ForeignKey("users.id"), nullable=False),
    Column("question", Text, nullable=False),
    Column("config", String(64), nullable=False, server_default="default"),
    Column("status", String(16), nullable=False),  # running | answered | refused | failed
    Column("sql", Text),
    Column("tables", JSONB, nullable=False, server_default="[]"),
    Column("answer", Text),
    Column("assumptions", JSONB, nullable=False, server_default="[]"),
    Column("columns", JSONB),
    Column("rows", JSONB),  # at most ERP_MAX_ROWS rows, for the detail view and CSV export
    Column("row_count", Integer),
    Column("truncated", Boolean, nullable=False, server_default="false"),
    Column("error_code", String(64)),
    Column("error", Text),
    Column("cost_inr", Numeric(14, 6)),
    Column("latency_ms", Integer),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("finished_at", DateTime(timezone=True)),
    Index("ix_questions_user_created", "user_id", "created_at"),
)

question_events = Table(
    "question_events",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("question_id", Uuid, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False),
    Column("seq", Integer, nullable=False),
    Column("type", String(16), nullable=False),
    Column("data", JSONB, nullable=False),
    Column("at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("question_id", "seq"),
)

feedback = Table(
    "feedback",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("question_id", Uuid, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Uuid, ForeignKey("users.id"), nullable=False),
    Column("rating", SmallInteger, nullable=False),
    Column("comment", Text),
    Column("at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("rating IN (-1, 1)", name="rating"),
    UniqueConstraint("question_id", "user_id"),
)
