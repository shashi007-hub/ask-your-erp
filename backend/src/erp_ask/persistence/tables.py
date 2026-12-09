"""App database tables (SQLAlchemy Core). The ERP database is never described here."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    Uuid,
    func,
)

metadata = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
    }
)


def _created_at() -> Column[datetime]:
    return Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now())


users = Table(
    "users",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("username", String(64), nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    Column("is_admin", Boolean, nullable=False, server_default="false"),
    _created_at(),
)

sessions = Table(
    "sessions",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    _created_at(),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("revoked_at", DateTime(timezone=True)),
    Index("ix_sessions_user_id", "user_id"),
)

llm_calls = Table(
    "llm_calls",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    # FKs to questions / index_jobs are added when those tables exist (P1/P2).
    Column("question_id", Uuid),
    Column("index_job_id", Uuid),
    Column("step", String(64), nullable=False),
    Column("model", String(128), nullable=False),
    Column("prompt_version", String(32)),
    Column("prompt_tokens", Integer, nullable=False),
    Column("completion_tokens", Integer, nullable=False),  # includes reasoning tokens
    Column("cached_tokens", Integer, nullable=False, server_default="0"),  # part of prompt
    Column("reasoning_tokens", Integer, nullable=False, server_default="0"),
    Column("tokens_estimated", Boolean, nullable=False),
    Column("cached", Boolean, nullable=False, server_default="false"),
    Column("cost_inr", Numeric(14, 6), nullable=False),
    Column("latency_ms", Integer, nullable=False),
    Column("at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("source", String(8), nullable=False, server_default="app"),  # app | eval
    Index("ix_llm_calls_at", "at"),
    Index("ix_llm_calls_question_id", "question_id"),
)

budget_settings = Table(
    "budget_settings",
    metadata,
    # Single-row table: id is always 1.
    Column("id", SmallInteger, primary_key=True),
    Column("monthly_inr", Numeric(12, 2), nullable=False),
    Column("hard_stop", Boolean, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("id = 1", name="single_row"),
)
