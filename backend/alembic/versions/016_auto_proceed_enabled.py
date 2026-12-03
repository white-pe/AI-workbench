"""add auto_proceed_enabled on events

Revision ID: 016
Revises: 015
Create Date: 2026-06-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from linli_workbench.persistence.db.models import EVENTS_TABLE

revision: str = "016"
down_revision: Union[str, None] = "015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(column: str) -> bool:
    return any(
        item["name"] == column for item in sa.inspect(op.get_bind()).get_columns(EVENTS_TABLE)
    )


def upgrade() -> None:
    if not _column_exists("auto_proceed_enabled"):
        op.add_column(
            EVENTS_TABLE,
            sa.Column(
                "auto_proceed_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
        )


def downgrade() -> None:
    if _column_exists("auto_proceed_enabled"):
        op.drop_column(EVENTS_TABLE, "auto_proceed_enabled")
