"""add notify_collab_email_enabled to user settings

Revision ID: 012
Revises: 011
Create Date: 2026-05-29
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from linli_workbench.persistence.db.models import USER_SETTINGS_TABLE

revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(col["name"] == column for col in insp.get_columns(table))


def upgrade() -> None:
    if not _column_exists(USER_SETTINGS_TABLE, "notify_collab_email_enabled"):
        op.add_column(
            USER_SETTINGS_TABLE,
            sa.Column(
                "notify_collab_email_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )


def downgrade() -> None:
    if _column_exists(USER_SETTINGS_TABLE, "notify_collab_email_enabled"):
        op.drop_column(USER_SETTINGS_TABLE, "notify_collab_email_enabled")
