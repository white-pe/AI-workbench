"""initial event tables (workbench_* prefix for shared linli-cloud schema)

Revision ID: 001
Revises:
Create Date: 2026-05-25

"""

from typing import Sequence, Union

from alembic import op

from linli_workbench.persistence.db.models import Base

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind)
