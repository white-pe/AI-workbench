"""widen message id columns for workflow agent turns

Revision ID: 002
Revises: 001
Create Date: 2026-05-25

Agent turn ids include event_id, run_id, and node_id (e.g. node_generate_markdown)
and can exceed 64 characters.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from linli_workbench.persistence.db.models import EVENT_WORKFLOW_STEPS_TABLE, MESSAGES_TABLE

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        EVENT_WORKFLOW_STEPS_TABLE,
        "message_id",
        existing_type=sa.String(64),
        type_=sa.String(128),
        existing_nullable=True,
    )
    op.alter_column(
        MESSAGES_TABLE,
        "id",
        existing_type=sa.String(64),
        type_=sa.String(128),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        MESSAGES_TABLE,
        "id",
        existing_type=sa.String(128),
        type_=sa.String(64),
        existing_nullable=False,
    )
    op.alter_column(
        EVENT_WORKFLOW_STEPS_TABLE,
        "message_id",
        existing_type=sa.String(128),
        type_=sa.String(64),
        existing_nullable=True,
    )
