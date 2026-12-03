"""add notification tables and event creator

Revision ID: 006
Revises: 005
Create Date: 2026-05-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import EVENTS_TABLE, NOTIFICATIONS_TABLE, USER_SETTINGS_TABLE

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(col["name"] == column for col in insp.get_columns(table))


def _table_exists(table: str) -> bool:
    bind = op.get_bind()
    return sa.inspect(bind).has_table(table)


def upgrade() -> None:
    if not _column_exists(EVENTS_TABLE, "created_by_user_id"):
        op.add_column(EVENTS_TABLE, sa.Column("created_by_user_id", sa.BigInteger(), nullable=True))

    if not _table_exists(USER_SETTINGS_TABLE):
        op.create_table(
            USER_SETTINGS_TABLE,
            sa.Column("user_id", sa.BigInteger(), nullable=False),
            sa.Column("notify_email_enabled", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("notify_web_enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("created_at", mysql.DATETIME(fsp=3), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(3)")),
            sa.Column(
                "updated_at",
                mysql.DATETIME(fsp=3),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)"),
            ),
            sa.PrimaryKeyConstraint("user_id"),
        )
        op.create_index(f"ix_{USER_SETTINGS_TABLE}_user_id", USER_SETTINGS_TABLE, ["user_id"], unique=False)

    if not _table_exists(NOTIFICATIONS_TABLE):
        op.create_table(
            NOTIFICATIONS_TABLE,
            sa.Column("id", sa.String(length=64), nullable=False),
            sa.Column("user_id", sa.BigInteger(), nullable=False),
            sa.Column("event_id", sa.String(length=64), nullable=False),
            sa.Column("pending_action_id", sa.String(length=64), nullable=False),
            sa.Column("kind", sa.String(length=32), nullable=False, server_default="human_action_required"),
            sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("email_status", sa.String(length=16), nullable=False, server_default="skipped"),
            sa.Column("read_at", mysql.DATETIME(fsp=3), nullable=True),
            sa.Column("created_at", mysql.DATETIME(fsp=3), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(3)")),
            sa.Column(
                "updated_at",
                mysql.DATETIME(fsp=3),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)"),
            ),
            sa.ForeignKeyConstraint(["event_id"], [f"{EVENTS_TABLE}.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "event_id",
                "pending_action_id",
                "user_id",
                "kind",
                name=f"uq_{NOTIFICATIONS_TABLE}_idem",
            ),
        )
        op.create_index(f"ix_{NOTIFICATIONS_TABLE}_user_read", NOTIFICATIONS_TABLE, ["user_id", "read_at"], unique=False)


def downgrade() -> None:
    if _table_exists(NOTIFICATIONS_TABLE):
        op.drop_index(f"ix_{NOTIFICATIONS_TABLE}_user_read", table_name=NOTIFICATIONS_TABLE)
        op.drop_table(NOTIFICATIONS_TABLE)
    if _table_exists(USER_SETTINGS_TABLE):
        op.drop_index(f"ix_{USER_SETTINGS_TABLE}_user_id", table_name=USER_SETTINGS_TABLE)
        op.drop_table(USER_SETTINGS_TABLE)
    if _column_exists(EVENTS_TABLE, "created_by_user_id"):
        op.drop_column(EVENTS_TABLE, "created_by_user_id")
