"""row timestamps as DATETIME(3) with MySQL defaults; child tables + events/agent_sessions migrate

Revision ID: 003
Revises: 002
Create Date: 2026-05-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import (
    AGENT_SESSIONS_TABLE,
    AUDIT_LOGS_TABLE,
    EVENT_FILES_TABLE,
    EVENT_MEMBERS_TABLE,
    EVENT_STAGED_FILES_TABLE,
    EVENT_WORKFLOW_EDGES_TABLE,
    EVENT_WORKFLOW_STEPS_TABLE,
    EVENTS_TABLE,
    MESSAGES_TABLE,
    PENDING_HUMAN_ACTIONS_TABLE,
    WORKFLOW_RUNS_TABLE,
    WORKFLOW_SPECS_TABLE,
)

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DT = mysql.DATETIME(fsp=3)
_TS_DEFAULT = sa.text("CURRENT_TIMESTAMP(3)")
_TS_ON_UPDATE = sa.text("CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)")


def _api_dt_from_event_str(column: str, *, event_created: str = "e.created_at") -> str:
    """Parse API-style datetime or HH:MM using parent event VARCHAR timestamps."""
    return f"""COALESCE(
        IF({column} REGEXP '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}',
           STR_TO_DATE({column}, '%Y-%m-%d %H:%i'),
           NULL),
        IF({column} REGEXP '^[0-9]{{1,2}}:[0-9]{{2}}$',
           STR_TO_DATE(
               CONCAT(DATE(STR_TO_DATE({event_created}, '%Y-%m-%d %H:%i')), ' ', {column}),
               '%Y-%m-%d %H:%i'
           ),
           NULL),
        STR_TO_DATE({event_created}, '%Y-%m-%d %H:%i')
    )"""


def _api_dt_optional(column: str, *, event_fallback: str) -> str:
    return f"""COALESCE(
        IF({column} IS NOT NULL AND {column} != '' AND {column} REGEXP '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}',
           STR_TO_DATE({column}, '%Y-%m-%d %H:%i'),
           NULL),
        IF({column} IS NOT NULL AND {column} != '' AND {column} REGEXP '^[0-9]{{1,2}}:[0-9]{{2}}$',
           STR_TO_DATE(
               CONCAT(DATE(STR_TO_DATE({event_fallback}, '%Y-%m-%d %H:%i')), ' ', {column}),
               '%Y-%m-%d %H:%i'
           ),
           NULL),
        STR_TO_DATE({event_fallback}, '%Y-%m-%d %H:%i')
    )"""


def _event_dt(column: str = "e.created_at") -> str:
    return f"STR_TO_DATE({column}, '%Y-%m-%d %H:%i')"


def _column_exists(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(col["name"] == column for col in insp.get_columns(table))


def _is_string_column(table: str, column: str) -> bool:
    if not _column_exists(table, column):
        return False
    bind = op.get_bind()
    col = next(c for c in sa.inspect(bind).get_columns(table) if c["name"] == column)
    type_name = str(col["type"]).upper()
    return "VARCHAR" in type_name or "CHAR" in type_name


def _add_timestamp_columns(table: str) -> None:
    if not _column_exists(table, "created_at"):
        op.add_column(table, sa.Column("created_at", _DT, nullable=True))
    if not _column_exists(table, "updated_at"):
        op.add_column(table, sa.Column("updated_at", _DT, nullable=True))


def _unique_constraint_exists(table: str, name: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(uc.get("name") == name for uc in insp.get_unique_constraints(table))


def _finalize_timestamp_columns(table: str) -> None:
    if not _column_exists(table, "created_at"):
        return
    bind = op.get_bind()
    insp = sa.inspect(bind)
    created_col = next(c for c in insp.get_columns(table) if c["name"] == "created_at")
    if created_col.get("nullable") is not False:
        op.alter_column(
            table,
            "created_at",
            existing_type=_DT,
            nullable=False,
            server_default=_TS_DEFAULT,
        )
    updated_col = next(c for c in insp.get_columns(table) if c["name"] == "updated_at")
    if updated_col.get("nullable") is not False:
        op.alter_column(
            table,
            "updated_at",
            existing_type=_DT,
            nullable=False,
            server_default=_TS_ON_UPDATE,
        )


def upgrade() -> None:
    # --- Child tables: add nullable columns, backfill, NOT NULL + defaults ---
    child_tables = [
        EVENT_MEMBERS_TABLE,
        EVENT_WORKFLOW_STEPS_TABLE,
        EVENT_WORKFLOW_EDGES_TABLE,
        EVENT_FILES_TABLE,
        EVENT_STAGED_FILES_TABLE,
        MESSAGES_TABLE,
        WORKFLOW_SPECS_TABLE,
        WORKFLOW_RUNS_TABLE,
        PENDING_HUMAN_ACTIONS_TABLE,
        AUDIT_LOGS_TABLE,
    ]
    for table in child_tables:
        _add_timestamp_columns(table)

    msg_dt = _api_dt_from_event_str("m.message_at")
    msg_dt_upd = _api_dt_from_event_str("m.message_at", event_created="e.updated_at")
    op.execute(
        f"""
        UPDATE {MESSAGES_TABLE} m
        INNER JOIN {EVENTS_TABLE} e ON e.id = m.event_id
        SET m.created_at = {msg_dt},
            m.updated_at = {msg_dt_upd}
        """
    )
    file_dt = _api_dt_from_event_str("f.`when`")
    file_dt_upd = _api_dt_from_event_str("f.`when`", event_created="e.updated_at")
    for table in (EVENT_FILES_TABLE, EVENT_STAGED_FILES_TABLE):
        op.execute(
            f"""
            UPDATE {table} f
            INNER JOIN {EVENTS_TABLE} e ON e.id = f.event_id
            SET f.created_at = {file_dt},
                f.updated_at = {file_dt_upd}
            """
        )
    audit_created = _api_dt_from_event_str("a.at")
    audit_updated = _api_dt_from_event_str("a.at", event_created="e.updated_at")
    op.execute(
        f"""
        UPDATE {AUDIT_LOGS_TABLE} a
        INNER JOIN {EVENTS_TABLE} e ON e.id = a.event_id
        SET a.created_at = {audit_created},
            a.updated_at = {audit_updated}
        """
    )
    op.execute(
        f"""
        UPDATE {WORKFLOW_RUNS_TABLE} r
        INNER JOIN {EVENTS_TABLE} e ON e.id = r.event_id
        SET r.created_at = {_api_dt_optional('r.started_at', event_fallback='e.created_at')},
            r.updated_at = COALESCE(
                {_api_dt_optional('r.ended_at', event_fallback='e.updated_at')},
                {_api_dt_optional('r.started_at', event_fallback='e.updated_at')},
                {_event_dt('e.updated_at')}
            )
        """
    )
    op.execute(
        f"""
        UPDATE {EVENT_WORKFLOW_STEPS_TABLE} s
        INNER JOIN {EVENTS_TABLE} e ON e.id = s.event_id
        SET s.created_at = {_api_dt_optional('s.started_at', event_fallback='e.created_at')},
            s.updated_at = COALESCE(
                {_api_dt_optional('s.completed_at', event_fallback='e.updated_at')},
                {_api_dt_optional('s.started_at', event_fallback='e.updated_at')},
                {_event_dt('e.updated_at')}
            )
        """
    )
    for table in (
        EVENT_MEMBERS_TABLE,
        EVENT_WORKFLOW_EDGES_TABLE,
        WORKFLOW_SPECS_TABLE,
        PENDING_HUMAN_ACTIONS_TABLE,
    ):
        op.execute(
            f"""
            UPDATE {table} t
            INNER JOIN {EVENTS_TABLE} e ON e.id = t.event_id
            SET t.created_at = {_event_dt('e.created_at')},
                t.updated_at = {_event_dt('e.updated_at')}
            WHERE t.created_at IS NULL
            """
        )

    for table in child_tables:
        op.execute(
            f"""
            UPDATE {table} t
            INNER JOIN {EVENTS_TABLE} e ON e.id = t.event_id
            SET t.created_at = COALESCE(t.created_at, {_event_dt('e.created_at')}),
                t.updated_at = COALESCE(t.updated_at, {_event_dt('e.updated_at')})
            WHERE t.created_at IS NULL OR t.updated_at IS NULL
            """
        )
        _finalize_timestamp_columns(table)

    edge_uq = f"uq_{EVENT_WORKFLOW_EDGES_TABLE}_edge"
    if not _unique_constraint_exists(EVENT_WORKFLOW_EDGES_TABLE, edge_uq):
        op.create_unique_constraint(
            edge_uq,
            EVENT_WORKFLOW_EDGES_TABLE,
            ["event_id", "from_node_id", "to_node_id", "kind"],
        )

    # --- events: VARCHAR -> DATETIME(3) ---
    if _is_string_column(EVENTS_TABLE, "created_at"):
        if not _column_exists(EVENTS_TABLE, "created_at_dt"):
            op.add_column(EVENTS_TABLE, sa.Column("created_at_dt", _DT, nullable=True))
        if not _column_exists(EVENTS_TABLE, "updated_at_dt"):
            op.add_column(EVENTS_TABLE, sa.Column("updated_at_dt", _DT, nullable=True))
        op.execute(
            f"""
            UPDATE {EVENTS_TABLE}
            SET created_at_dt = STR_TO_DATE(created_at, '%Y-%m-%d %H:%i'),
                updated_at_dt = STR_TO_DATE(updated_at, '%Y-%m-%d %H:%i')
            WHERE created_at_dt IS NULL OR updated_at_dt IS NULL
            """
        )
        op.execute(
            f"""
            UPDATE {EVENTS_TABLE}
            SET created_at_dt = COALESCE(created_at_dt, CURRENT_TIMESTAMP(3)),
                updated_at_dt = COALESCE(updated_at_dt, created_at_dt, CURRENT_TIMESTAMP(3))
            WHERE created_at_dt IS NULL OR updated_at_dt IS NULL
            """
        )
        op.drop_column(EVENTS_TABLE, "created_at")
        op.drop_column(EVENTS_TABLE, "updated_at")
        op.alter_column(
            EVENTS_TABLE,
            "created_at_dt",
            new_column_name="created_at",
            existing_type=_DT,
            nullable=False,
            server_default=_TS_DEFAULT,
        )
        op.alter_column(
            EVENTS_TABLE,
            "updated_at_dt",
            new_column_name="updated_at",
            existing_type=_DT,
            nullable=False,
            server_default=_TS_ON_UPDATE,
        )

    # --- agent_sessions: VARCHAR -> DATETIME(3) ---
    if _is_string_column(AGENT_SESSIONS_TABLE, "created_at"):
        if not _column_exists(AGENT_SESSIONS_TABLE, "created_at_dt"):
            op.add_column(AGENT_SESSIONS_TABLE, sa.Column("created_at_dt", _DT, nullable=True))
        if not _column_exists(AGENT_SESSIONS_TABLE, "updated_at_dt"):
            op.add_column(AGENT_SESSIONS_TABLE, sa.Column("updated_at_dt", _DT, nullable=True))
        op.execute(
            f"""
            UPDATE {AGENT_SESSIONS_TABLE}
            SET created_at_dt = STR_TO_DATE(created_at, '%Y-%m-%d %H:%i'),
                updated_at_dt = STR_TO_DATE(updated_at, '%Y-%m-%d %H:%i')
            WHERE created_at_dt IS NULL OR updated_at_dt IS NULL
            """
        )
        op.execute(
            f"""
            UPDATE {AGENT_SESSIONS_TABLE} s
            INNER JOIN {EVENTS_TABLE} e ON e.id = s.event_id
            SET s.created_at_dt = COALESCE(s.created_at_dt, e.created_at),
                s.updated_at_dt = COALESCE(s.updated_at_dt, e.updated_at)
            WHERE s.created_at_dt IS NULL OR s.updated_at_dt IS NULL
            """
        )
        op.drop_column(AGENT_SESSIONS_TABLE, "created_at")
        op.drop_column(AGENT_SESSIONS_TABLE, "updated_at")
        op.alter_column(
            AGENT_SESSIONS_TABLE,
            "created_at_dt",
            new_column_name="created_at",
            existing_type=_DT,
            nullable=False,
            server_default=_TS_DEFAULT,
        )
        op.alter_column(
            AGENT_SESSIONS_TABLE,
            "updated_at_dt",
            new_column_name="updated_at",
            existing_type=_DT,
            nullable=False,
            server_default=_TS_ON_UPDATE,
        )


def downgrade() -> None:
    op.drop_constraint(f"uq_{EVENT_WORKFLOW_EDGES_TABLE}_edge", EVENT_WORKFLOW_EDGES_TABLE, type_="unique")

    op.add_column(AGENT_SESSIONS_TABLE, sa.Column("created_at_str", sa.String(32), nullable=True))
    op.add_column(AGENT_SESSIONS_TABLE, sa.Column("updated_at_str", sa.String(32), nullable=True))
    op.execute(
        f"""
        UPDATE {AGENT_SESSIONS_TABLE}
        SET created_at_str = DATE_FORMAT(created_at, '%Y-%m-%d %H:%i'),
            updated_at_str = DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i')
        """
    )
    op.drop_column(AGENT_SESSIONS_TABLE, "created_at")
    op.drop_column(AGENT_SESSIONS_TABLE, "updated_at")
    op.alter_column(
        AGENT_SESSIONS_TABLE,
        "created_at_str",
        new_column_name="created_at",
        existing_type=sa.String(32),
        nullable=False,
    )
    op.alter_column(
        AGENT_SESSIONS_TABLE,
        "updated_at_str",
        new_column_name="updated_at",
        existing_type=sa.String(32),
        nullable=False,
    )

    op.add_column(EVENTS_TABLE, sa.Column("created_at_str", sa.String(32), nullable=True))
    op.add_column(EVENTS_TABLE, sa.Column("updated_at_str", sa.String(32), nullable=True))
    op.execute(
        f"""
        UPDATE {EVENTS_TABLE}
        SET created_at_str = DATE_FORMAT(created_at, '%Y-%m-%d %H:%i'),
            updated_at_str = DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i')
        """
    )
    op.drop_column(EVENTS_TABLE, "created_at")
    op.drop_column(EVENTS_TABLE, "updated_at")
    op.alter_column(
        EVENTS_TABLE,
        "created_at_str",
        new_column_name="created_at",
        existing_type=sa.String(32),
        nullable=False,
    )
    op.alter_column(
        EVENTS_TABLE,
        "updated_at_str",
        new_column_name="updated_at",
        existing_type=sa.String(32),
        nullable=False,
    )

    for table in reversed(
        [
            EVENT_MEMBERS_TABLE,
            EVENT_WORKFLOW_STEPS_TABLE,
            EVENT_WORKFLOW_EDGES_TABLE,
            EVENT_FILES_TABLE,
            EVENT_STAGED_FILES_TABLE,
            MESSAGES_TABLE,
            WORKFLOW_SPECS_TABLE,
            WORKFLOW_RUNS_TABLE,
            PENDING_HUMAN_ACTIONS_TABLE,
            AUDIT_LOGS_TABLE,
        ]
    ):
        op.drop_column(table, "updated_at")
        op.drop_column(table, "created_at")
