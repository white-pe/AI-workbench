"""business data sources, write log, event.data_source_id

Revision ID: 010
Revises: 009
Create Date: 2026-05-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import (
    BUSINESS_WRITE_LOG_TABLE,
    DATA_SOURCES_TABLE,
    EVENTS_TABLE,
)

revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_SYSTEM_DS_ID = "ds-system-customs-demo"


def _table_exists(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _column_exists(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    if not insp.has_table(table):
        return False
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _table_exists(DATA_SOURCES_TABLE):
        op.create_table(
            DATA_SOURCES_TABLE,
            sa.Column("id", sa.String(64), nullable=False),
            sa.Column("name", sa.String(128), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("kind", sa.String(16), nullable=False, server_default="managed"),
            sa.Column("business_package", sa.String(64), nullable=False),
            sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("created_by_user_id", sa.BigInteger(), nullable=True),
            sa.Column("connection_mode", sa.String(16), nullable=False, server_default="shared"),
            sa.Column("status", sa.String(16), nullable=False, server_default="active"),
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
            f"ix_{DATA_SOURCES_TABLE}_owner",
            DATA_SOURCES_TABLE,
            ["created_by_user_id"],
        )
        op.create_index(
            f"ix_{DATA_SOURCES_TABLE}_system",
            DATA_SOURCES_TABLE,
            ["is_system"],
        )

    if not _table_exists(BUSINESS_WRITE_LOG_TABLE):
        op.create_table(
            BUSINESS_WRITE_LOG_TABLE,
            sa.Column("id", sa.String(64), nullable=False),
            sa.Column("event_id", sa.String(64), nullable=False),
            sa.Column("node_id", sa.String(64), nullable=True),
            sa.Column("run_id", sa.String(64), nullable=True),
            sa.Column("data_source_id", sa.String(64), nullable=False),
            sa.Column("operation", sa.String(128), nullable=False),
            sa.Column("idempotency_key", sa.String(255), nullable=False),
            sa.Column("status", sa.String(16), nullable=False),
            sa.Column("result_refs", mysql.JSON(), nullable=True),
            sa.Column("error", sa.Text(), nullable=True),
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
                "event_id",
                "idempotency_key",
                name=f"uq_{BUSINESS_WRITE_LOG_TABLE}_idempotency",
            ),
        )
        op.create_index(
            f"ix_{BUSINESS_WRITE_LOG_TABLE}_event",
            BUSINESS_WRITE_LOG_TABLE,
            ["event_id"],
        )

    if not _column_exists(EVENTS_TABLE, "data_source_id"):
        op.add_column(
            EVENTS_TABLE,
            sa.Column("data_source_id", sa.String(64), nullable=True),
        )

    bind = op.get_bind()
    if (
        _table_exists(DATA_SOURCES_TABLE)
        and _column_exists(DATA_SOURCES_TABLE, "business_package")
        and _column_exists(DATA_SOURCES_TABLE, "is_system")
    ):
        exists = bind.execute(
            sa.text(f"SELECT 1 FROM {DATA_SOURCES_TABLE} WHERE id = :id"),
            {"id": _SYSTEM_DS_ID},
        ).first()
        if not exists:
            bind.execute(
                sa.text(
                    f"""
                    INSERT INTO {DATA_SOURCES_TABLE}
                    (id, name, description, kind, business_package, is_system,
                     created_by_user_id, connection_mode, status)
                    VALUES
                    (:id, :name, :description, 'managed', 'customs_v1', 1,
                     NULL, 'shared', 'active')
                    """
                ),
                {
                    "id": _SYSTEM_DS_ID,
                    "name": "报关演示库",
                    "description": "系统预置报关业务托管数据源（customs_v1）",
                },
            )


def downgrade() -> None:
    if _column_exists(EVENTS_TABLE, "data_source_id"):
        op.drop_column(EVENTS_TABLE, "data_source_id")
    if _table_exists(BUSINESS_WRITE_LOG_TABLE):
        op.drop_table(BUSINESS_WRITE_LOG_TABLE)
    if _table_exists(DATA_SOURCES_TABLE):
        op.drop_table(DATA_SOURCES_TABLE)
