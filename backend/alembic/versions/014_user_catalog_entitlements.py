"""per-user catalog entitlements (agent_ids / manager_ids JSON)

Revision ID: 014
Revises: 013
Create Date: 2026-06-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import USER_CATALOG_ENTITLEMENTS_TABLE

revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DATETIME = mysql.DATETIME(fsp=3)


def _table_exists(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if _table_exists(USER_CATALOG_ENTITLEMENTS_TABLE):
        return
    op.create_table(
        USER_CATALOG_ENTITLEMENTS_TABLE,
        sa.Column("user_id", sa.BigInteger(), primary_key=True, nullable=False),
        sa.Column("agent_ids", sa.JSON(), nullable=True),
        sa.Column("manager_ids", sa.JSON(), nullable=True),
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


def downgrade() -> None:
    if _table_exists(USER_CATALOG_ENTITLEMENTS_TABLE):
        op.drop_table(USER_CATALOG_ENTITLEMENTS_TABLE)
