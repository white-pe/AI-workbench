"""workbench_schema_records with FK to data_sources

Revision ID: 018
Revises: 017
Create Date: 2026-06-17
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import DATA_SOURCES_TABLE, SCHEMA_RECORDS_TABLE

revision: str = "018"
down_revision: Union[str, None] = "017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if _table_exists(SCHEMA_RECORDS_TABLE):
        return

    op.create_table(
        SCHEMA_RECORDS_TABLE,
        sa.Column("id", sa.String(64), nullable=False),
        sa.Column("data_source_id", sa.String(64), nullable=False),
        sa.Column("table_key", sa.String(64), nullable=False),
        sa.Column("row_key", sa.String(255), nullable=False),
        sa.Column("payload", mysql.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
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
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            [f"{DATA_SOURCES_TABLE}.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "data_source_id",
            "table_key",
            "row_key",
            name=f"uq_{SCHEMA_RECORDS_TABLE}_scope",
        ),
    )
    op.create_index(
        f"ix_{SCHEMA_RECORDS_TABLE}_source_table",
        SCHEMA_RECORDS_TABLE,
        ["data_source_id", "table_key"],
    )


def downgrade() -> None:
    if _table_exists(SCHEMA_RECORDS_TABLE):
        op.drop_table(SCHEMA_RECORDS_TABLE)
