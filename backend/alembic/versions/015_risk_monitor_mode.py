"""add risk_monitor_mode on events

Revision ID: 015
Revises: 014
Create Date: 2026-06-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from linli_workbench.persistence.db.models import EVENTS_TABLE

revision: str = "015"
down_revision: Union[str, None] = "014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(column: str) -> bool:
    return any(
        item["name"] == column for item in sa.inspect(op.get_bind()).get_columns(EVENTS_TABLE)
    )


def upgrade() -> None:
    if not _column_exists("risk_monitor_mode"):
        op.add_column(
            EVENTS_TABLE,
            sa.Column(
                "risk_monitor_mode",
                sa.String(16),
                nullable=False,
                server_default="strict",
            ),
        )


def downgrade() -> None:
    if _column_exists("risk_monitor_mode"):
        op.drop_column(EVENTS_TABLE, "risk_monitor_mode")
