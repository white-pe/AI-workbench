"""add oss_sync_state to event file tables

Revision ID: 013
Revises: 012
Create Date: 2026-06-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from linli_workbench.persistence.db.models import EVENT_FILES_TABLE, EVENT_STAGED_FILES_TABLE

revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(col["name"] == column for col in insp.get_columns(table))


def upgrade() -> None:
    for table in (EVENT_FILES_TABLE, EVENT_STAGED_FILES_TABLE):
        if not _column_exists(table, "oss_sync_state"):
            op.add_column(
                table,
                sa.Column("oss_sync_state", sa.String(16), nullable=True),
            )


def downgrade() -> None:
    for table in (EVENT_FILES_TABLE, EVENT_STAGED_FILES_TABLE):
        if _column_exists(table, "oss_sync_state"):
            op.drop_column(table, "oss_sync_state")
