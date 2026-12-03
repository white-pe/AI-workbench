"""event participants (human collaborators)

Revision ID: 011
Revises: 010
Create Date: 2026-05-28
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import EVENT_PARTICIPANTS_TABLE, EVENTS_TABLE

revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DATETIME = mysql.DATETIME(fsp=3)


def _table_exists(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if _table_exists(EVENT_PARTICIPANTS_TABLE):
        return
    op.create_table(
        EVENT_PARTICIPANTS_TABLE,
        sa.Column(
            "event_id",
            sa.String(64),
            sa.ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("user_id", sa.BigInteger(), primary_key=True, nullable=False),
        sa.Column(
            "invited_at",
            _DATETIME,
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(3)"),
        ),
        sa.Column(
            "created_at",
            _DATETIME,
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(3)"),
        ),
        sa.Column(
            "updated_at",
            _DATETIME,
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)"),
        ),
    )
    op.create_index(
        f"ix_{EVENT_PARTICIPANTS_TABLE}_user_id",
        EVENT_PARTICIPANTS_TABLE,
        ["user_id"],
    )


def downgrade() -> None:
    if _table_exists(EVENT_PARTICIPANTS_TABLE):
        op.drop_table(EVENT_PARTICIPANTS_TABLE)
