"""persist risk monitoring selection and assessments on events

Revision ID: 007
Revises: 006
Create Date: 2026-05-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import EVENTS_TABLE

revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(column: str) -> bool:
    return any(
        item["name"] == column for item in sa.inspect(op.get_bind()).get_columns(EVENTS_TABLE)
    )


def upgrade() -> None:
    if not _column_exists("risk_monitor_agent_id"):
        op.add_column(EVENTS_TABLE, sa.Column("risk_monitor_agent_id", sa.String(64), nullable=True))
    if not _column_exists("risk_assessments"):
        op.add_column(EVENTS_TABLE, sa.Column("risk_assessments", mysql.JSON(), nullable=True))


def downgrade() -> None:
    if _column_exists("risk_assessments"):
        op.drop_column(EVENTS_TABLE, "risk_assessments")
    if _column_exists("risk_monitor_agent_id"):
        op.drop_column(EVENTS_TABLE, "risk_monitor_agent_id")
