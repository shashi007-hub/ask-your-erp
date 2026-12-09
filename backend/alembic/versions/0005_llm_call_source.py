"""llm_calls.source: 'app' or 'eval', so Spend separates real use from eval runs

Existing eval calls are recognised by a question id that never reached the questions table
(eval runs do not store questions).

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "llm_calls", sa.Column("source", sa.String(length=8), server_default="app", nullable=False)
    )
    op.execute(
        "UPDATE llm_calls SET source = 'eval' WHERE question_id IS NOT NULL "
        "AND question_id NOT IN (SELECT id FROM questions)"
    )


def downgrade() -> None:
    op.drop_column("llm_calls", "source")
