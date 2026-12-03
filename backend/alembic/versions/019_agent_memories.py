"""agent memories for repeated workflow nodes

Revision ID: 019
Revises: 018
Create Date: 2026-06-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import AGENT_MEMORIES_TABLE

revision: str = "019"
down_revision: Union[str, None] = "018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if _table_exists(AGENT_MEMORIES_TABLE):
        return

    op.create_table(
        AGENT_MEMORIES_TABLE,
        sa.Column("id", sa.String(64), nullable=False),
        sa.Column("agent_id", sa.String(64), nullable=False),
        sa.Column("agent_name", sa.String(128), nullable=False, server_default=""),
        sa.Column("task_signature", sa.String(64), nullable=False),
        sa.Column("task_text", sa.Text(), nullable=False),
        sa.Column("memory_summary", sa.Text(), nullable=False),
        sa.Column("usage_hint", sa.Text(), nullable=False),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_event_id", sa.String(64), nullable=True),
        sa.Column("last_node_id", sa.String(64), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("payload", mysql.JSON(), nullable=True),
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
        sa.UniqueConstraint(
            "agent_id",
            "task_signature",
            name=f"uq_{AGENT_MEMORIES_TABLE}_agent_signature",
        ),
    )
    op.create_index(
        f"ix_{AGENT_MEMORIES_TABLE}_agent_status",
        AGENT_MEMORIES_TABLE,
        ["agent_id", "status"],
    )
    op.create_index(
        f"ix_{AGENT_MEMORIES_TABLE}_updated",
        AGENT_MEMORIES_TABLE,
        ["updated_at"],
    )


def downgrade() -> None:
    if _table_exists(AGENT_MEMORIES_TABLE):
        op.drop_table(AGENT_MEMORIES_TABLE)
