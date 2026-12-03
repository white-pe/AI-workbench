"""data source schema_json; drop business_package/is_system

Revision ID: 017
Revises: 016
Create Date: 2026-06-17
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import DATA_SOURCES_TABLE

revision: str = "017"
down_revision: Union[str, None] = "016"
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


def _index_exists(table: str, index_name: str) -> bool:
    insp = sa.inspect(op.get_bind())
    if not insp.has_table(table):
        return False
    return index_name in {idx["name"] for idx in insp.get_indexes(table)}


def upgrade() -> None:
    if not _table_exists(DATA_SOURCES_TABLE):
        return

    bind = op.get_bind()

    if not _column_exists(DATA_SOURCES_TABLE, "schema_json"):
        op.add_column(
            DATA_SOURCES_TABLE,
            sa.Column("schema_json", mysql.JSON(), nullable=True),
        )
    if not _column_exists(DATA_SOURCES_TABLE, "table_count"):
        op.add_column(
            DATA_SOURCES_TABLE,
            sa.Column("table_count", sa.Integer(), nullable=True),
        )

    bind.execute(
        sa.text(f"DELETE FROM {DATA_SOURCES_TABLE} WHERE id = :id"),
        {"id": _SYSTEM_DS_ID},
    )
    bind.execute(
        sa.text(f"DELETE FROM {DATA_SOURCES_TABLE} WHERE schema_json IS NULL"),
    )

    system_index = f"ix_{DATA_SOURCES_TABLE}_system"
    if _index_exists(DATA_SOURCES_TABLE, system_index):
        op.drop_index(system_index, table_name=DATA_SOURCES_TABLE)

    if _column_exists(DATA_SOURCES_TABLE, "business_package"):
        op.drop_column(DATA_SOURCES_TABLE, "business_package")
    if _column_exists(DATA_SOURCES_TABLE, "is_system"):
        op.drop_column(DATA_SOURCES_TABLE, "is_system")

    op.alter_column(
        DATA_SOURCES_TABLE,
        "schema_json",
        existing_type=mysql.JSON(),
        nullable=False,
    )
    op.alter_column(
        DATA_SOURCES_TABLE,
        "table_count",
        existing_type=sa.Integer(),
        nullable=False,
    )


def downgrade() -> None:
    if not _table_exists(DATA_SOURCES_TABLE):
        return

    bind = op.get_bind()
    bind.execute(sa.text(f"DELETE FROM {DATA_SOURCES_TABLE}"))

    if _column_exists(DATA_SOURCES_TABLE, "schema_json"):
        op.drop_column(DATA_SOURCES_TABLE, "schema_json")
    if _column_exists(DATA_SOURCES_TABLE, "table_count"):
        op.drop_column(DATA_SOURCES_TABLE, "table_count")

    if not _column_exists(DATA_SOURCES_TABLE, "business_package"):
        op.add_column(
            DATA_SOURCES_TABLE,
            sa.Column("business_package", sa.String(64), nullable=False),
        )
    if not _column_exists(DATA_SOURCES_TABLE, "is_system"):
        op.add_column(
            DATA_SOURCES_TABLE,
            sa.Column(
                "is_system",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )
        op.create_index(
            f"ix_{DATA_SOURCES_TABLE}_system",
            DATA_SOURCES_TABLE,
            ["is_system"],
        )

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
