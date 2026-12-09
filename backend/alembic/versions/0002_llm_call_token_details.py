"""llm_calls: cached and reasoning token counts

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "llm_calls", sa.Column("cached_tokens", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column(
        "llm_calls",
        sa.Column("reasoning_tokens", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("llm_calls", "reasoning_tokens")
    op.drop_column("llm_calls", "cached_tokens")
