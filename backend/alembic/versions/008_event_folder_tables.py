"""add event folder tables for sidebar organization

Revision ID: 008
Revises: 007
Create Date: 2026-05-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import (
    EVENT_FOLDER_ITEMS_TABLE,
    EVENT_FOLDERS_TABLE,
    EVENTS_TABLE,
)

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if not _table_exists(EVENT_FOLDERS_TABLE):
        op.create_table(
            EVENT_FOLDERS_TABLE,
            sa.Column("id", sa.String(64), nullable=False),
            sa.Column("user_id", sa.BigInteger(), nullable=False),
            sa.Column("name", sa.String(80), nullable=False),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column(
                "created_at",
                mysql.DATETIME(fsp=3),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP(3)"),
            ),
            sa.Column(
                "updated_at",
                mysql.DATETIME(fsp=3),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)"),
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            f"ix_{EVENT_FOLDERS_TABLE}_user_sort",
            EVENT_FOLDERS_TABLE,
            ["user_id", "sort_order"],
        )

    if not _table_exists(EVENT_FOLDER_ITEMS_TABLE):
        op.create_table(
            EVENT_FOLDER_ITEMS_TABLE,
            sa.Column(
                "event_id",
                sa.String(64),
                sa.ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "folder_id",
                sa.String(64),
                sa.ForeignKey(f"{EVENT_FOLDERS_TABLE}.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("user_id", sa.BigInteger(), nullable=False),
            sa.PrimaryKeyConstraint("event_id"),
        )
        op.create_index(
            f"ix_{EVENT_FOLDER_ITEMS_TABLE}_folder",
            EVENT_FOLDER_ITEMS_TABLE,
            ["folder_id"],
        )
        op.create_index(
            f"ix_{EVENT_FOLDER_ITEMS_TABLE}_user_event",
            EVENT_FOLDER_ITEMS_TABLE,
            ["user_id", "event_id"],
            unique=True,
        )


def downgrade() -> None:
    if _table_exists(EVENT_FOLDER_ITEMS_TABLE):
        op.drop_table(EVENT_FOLDER_ITEMS_TABLE)
    if _table_exists(EVENT_FOLDERS_TABLE):
        op.drop_table(EVENT_FOLDERS_TABLE)
