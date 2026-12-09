"""Schema cards with their bge-m3 vector (pgvector) and a tsvector for the explorer search."""

from sqlalchemy import Column, Computed, DateTime, Integer, String, Table, Text, func
from sqlalchemy.dialects.postgresql import TSVECTOR

from erp_ask.persistence.tables import metadata
from erp_ask.persistence.vector_type import Vector

EMBEDDING_DIM = 1024  # bge-m3

schema_cards = Table(
    "schema_cards",
    metadata,
    Column("kind", String(16), primary_key=True),
    Column("key", String(128), primary_key=True),
    Column("label", Text, nullable=True),
    Column("text", Text, nullable=False),
    Column("description", Text, nullable=False, server_default=""),
    Column("source", String(16), nullable=False),
    Column("schema_hash", String(32), nullable=False),
    Column("column_count", Integer, nullable=False, server_default="0"),
    Column("row_estimate", Integer, nullable=False, server_default="-1"),
    Column("embedding", Vector(EMBEDDING_DIM), nullable=False),
    Column("tsv", TSVECTOR, Computed("to_tsvector('english', text)", persisted=True)),
    Column("built_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
