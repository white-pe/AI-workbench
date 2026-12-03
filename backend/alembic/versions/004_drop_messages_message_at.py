"""drop redundant workbench_messages.message_at (display time lives in payload.at)

Revision ID: 004
Revises: 003
Create Date: 2026-05-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from linli_workbench.persistence.db.models import MESSAGES_TABLE

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column(MESSAGES_TABLE, "message_at")


def downgrade() -> None:
    op.add_column(MESSAGES_TABLE, sa.Column("message_at", sa.String(32), nullable=True))
    op.execute(
        f"""
        UPDATE {MESSAGES_TABLE}
        SET message_at = COALESCE(
            JSON_UNQUOTE(JSON_EXTRACT(payload, '$.at')),
            DATE_FORMAT(created_at, '%Y-%m-%d %H:%i')
        )
        """
    )
    op.alter_column(
        MESSAGES_TABLE,
        "message_at",
        existing_type=sa.String(32),
        nullable=False,
    )
