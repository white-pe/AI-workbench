"""phase A: columnize messages / pending_human_actions / audit_logs payloads

Revision ID: 005
Revises: 004
Create Date: 2026-05-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import (
    AUDIT_LOGS_TABLE,
    EVENTS_TABLE,
    MESSAGES_TABLE,
    PENDING_HUMAN_ACTIONS_TABLE,
)

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_DT = mysql.DATETIME(fsp=3)


def _column_exists(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return any(col["name"] == column for col in insp.get_columns(table))


def _column_nullable(table: str, column: str) -> bool:
    bind = op.get_bind()
    col = next(c for c in sa.inspect(bind).get_columns(table) if c["name"] == column)
    return bool(col.get("nullable", True))


def _finalize_not_null(table: str, column: str, *, existing_type) -> None:
    if not _column_exists(table, column) or not _column_nullable(table, column):
        return
    op.alter_column(table, column, existing_type=existing_type, nullable=False)


def _api_dt_from_payload_at() -> str:
    """Parse payload.at with event created_at fallback (full date or HH:MM)."""
    return """COALESCE(
        IF(JSON_UNQUOTE(JSON_EXTRACT(m.payload, '$.at')) REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}',
           STR_TO_DATE(JSON_UNQUOTE(JSON_EXTRACT(m.payload, '$.at')), '%Y-%m-%d %H:%i'),
           NULL),
        IF(JSON_UNQUOTE(JSON_EXTRACT(m.payload, '$.at')) REGEXP '^[0-9]{1,2}:[0-9]{2}$',
           STR_TO_DATE(
               CONCAT(
                   DATE_FORMAT(e.created_at, '%Y-%m-%d'),
                   ' ',
                   JSON_UNQUOTE(JSON_EXTRACT(m.payload, '$.at'))
               ),
               '%Y-%m-%d %H:%i'
           ),
           NULL),
        e.created_at
    )"""


def upgrade() -> None:
    # --- messages ---
    if not _column_exists(MESSAGES_TABLE, "message_at"):
        op.add_column(MESSAGES_TABLE, sa.Column("message_at", _DT, nullable=True))
    if not _column_exists(MESSAGES_TABLE, "author"):
        op.add_column(MESSAGES_TABLE, sa.Column("author", sa.String(128), nullable=True))
    if not _column_exists(MESSAGES_TABLE, "author_role"):
        op.add_column(MESSAGES_TABLE, sa.Column("author_role", sa.String(32), nullable=True))

    op.execute(
        f"""
        UPDATE {MESSAGES_TABLE} m
        INNER JOIN {EVENTS_TABLE} e ON e.id = m.event_id
        SET m.message_at = {_api_dt_from_payload_at()},
            m.author = COALESCE(
                JSON_UNQUOTE(JSON_EXTRACT(m.payload, '$.author')),
                'Unknown'
            ),
            m.author_role = JSON_UNQUOTE(JSON_EXTRACT(m.payload, '$.authorRole'))
        WHERE m.message_at IS NULL OR m.author IS NULL
        """
    )
    _finalize_not_null(MESSAGES_TABLE, "message_at", existing_type=_DT)
    _finalize_not_null(MESSAGES_TABLE, "author", existing_type=sa.String(128))

    # --- pending_human_actions ---
    pending_cols = [
        ("node_id", sa.String(64)),
        ("agent_id", sa.String(64)),
        ("status", sa.String(32)),
        ("summary", sa.Text()),
        ("action_type", sa.String(32)),
        ("source", sa.String(32)),
        ("resolved", sa.Boolean()),
        ("resolution_text", sa.Text()),
        ("resolved_at", sa.String(32)),
        ("action_created_at", sa.String(32)),
        ("questions_json", mysql.JSON()),
        ("handoff_json", mysql.JSON()),
        ("available_actions_json", mysql.JSON()),
        ("resolution_files_json", mysql.JSON()),
    ]
    for name, col_type in pending_cols:
        if not _column_exists(PENDING_HUMAN_ACTIONS_TABLE, name):
            op.add_column(PENDING_HUMAN_ACTIONS_TABLE, sa.Column(name, col_type, nullable=True))

    op.execute(
        f"""
        UPDATE {PENDING_HUMAN_ACTIONS_TABLE} p
        SET
            p.node_id = JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.nodeId')),
            p.agent_id = JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.agentId')),
            p.status = JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.status')),
            p.summary = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.summary')), ''),
            p.action_type = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.actionType')), 'confirm'),
            p.source = COALESCE(JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.source')), 'agent_result'),
            p.resolved = COALESCE(JSON_EXTRACT(p.payload, '$.resolved'), false),
            p.resolution_text = JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.resolutionText')),
            p.resolved_at = JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.resolvedAt')),
            p.action_created_at = JSON_UNQUOTE(JSON_EXTRACT(p.payload, '$.createdAt')),
            p.questions_json = COALESCE(JSON_EXTRACT(p.payload, '$.questions'), JSON_ARRAY()),
            p.handoff_json = COALESCE(JSON_EXTRACT(p.payload, '$.handoff'), JSON_OBJECT()),
            p.available_actions_json = COALESCE(
                JSON_EXTRACT(p.payload, '$.availableActions'), JSON_ARRAY()
            ),
            p.resolution_files_json = COALESCE(
                JSON_EXTRACT(p.payload, '$.resolutionFiles'), JSON_ARRAY()
            ),
            p.payload = JSON_OBJECT()
        WHERE JSON_EXTRACT(p.payload, '$.nodeId') IS NOT NULL
           OR JSON_EXTRACT(p.payload, '$.status') IS NOT NULL
           OR JSON_EXTRACT(p.payload, '$.summary') IS NOT NULL
        """
    )
    op.execute(
        f"""
        UPDATE {PENDING_HUMAN_ACTIONS_TABLE}
        SET summary = ''
        WHERE summary IS NULL
        """
    )
    # MySQL forbids DEFAULT on TEXT/JSON; app layer supplies defaults on insert.
    _finalize_not_null(PENDING_HUMAN_ACTIONS_TABLE, "summary", existing_type=sa.Text())
    if _column_nullable(PENDING_HUMAN_ACTIONS_TABLE, "action_type"):
        op.alter_column(
            PENDING_HUMAN_ACTIONS_TABLE,
            "action_type",
            existing_type=sa.String(32),
            nullable=False,
            server_default="confirm",
        )
    if _column_nullable(PENDING_HUMAN_ACTIONS_TABLE, "source"):
        op.alter_column(
            PENDING_HUMAN_ACTIONS_TABLE,
            "source",
            existing_type=sa.String(32),
            nullable=False,
            server_default="agent_result",
        )
    if _column_nullable(PENDING_HUMAN_ACTIONS_TABLE, "resolved"):
        op.alter_column(
            PENDING_HUMAN_ACTIONS_TABLE,
            "resolved",
            existing_type=sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        )
    for json_col in (
        "questions_json",
        "handoff_json",
        "available_actions_json",
        "resolution_files_json",
    ):
        _finalize_not_null(
            PENDING_HUMAN_ACTIONS_TABLE, json_col, existing_type=mysql.JSON()
        )
    _finalize_not_null(PENDING_HUMAN_ACTIONS_TABLE, "payload", existing_type=mysql.JSON())

    # --- audit_logs ---
    audit_cols = [
        ("run_id", sa.String(64)),
        ("workflow_id", sa.String(64)),
        ("version", sa.Integer()),
        ("node_id", sa.String(64)),
        ("message_id", sa.String(128)),
        ("error_text", sa.Text()),
        ("reason", sa.String(255)),
        ("title", sa.String(255)),
    ]
    for name, col_type in audit_cols:
        if not _column_exists(AUDIT_LOGS_TABLE, name):
            op.add_column(AUDIT_LOGS_TABLE, sa.Column(name, col_type, nullable=True))

    op.execute(
        f"""
        UPDATE {AUDIT_LOGS_TABLE} a
        SET
            a.run_id = JSON_UNQUOTE(JSON_EXTRACT(a.payload, '$.run_id')),
            a.workflow_id = JSON_UNQUOTE(JSON_EXTRACT(a.payload, '$.workflow_id')),
            a.version = CAST(JSON_EXTRACT(a.payload, '$.version') AS UNSIGNED),
            a.node_id = JSON_UNQUOTE(JSON_EXTRACT(a.payload, '$.node_id')),
            a.message_id = JSON_UNQUOTE(JSON_EXTRACT(a.payload, '$.message_id')),
            a.error_text = JSON_UNQUOTE(JSON_EXTRACT(a.payload, '$.error')),
            a.reason = JSON_UNQUOTE(JSON_EXTRACT(a.payload, '$.reason')),
            a.title = JSON_UNQUOTE(JSON_EXTRACT(a.payload, '$.title')),
            a.payload = JSON_REMOVE(
                a.payload,
                '$.run_id',
                '$.workflow_id',
                '$.version',
                '$.node_id',
                '$.message_id',
                '$.error',
                '$.reason',
                '$.title'
            )
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        UPDATE {AUDIT_LOGS_TABLE} a
        SET a.payload = JSON_MERGE_PATCH(
            COALESCE(a.payload, JSON_OBJECT()),
            JSON_OBJECT(
                'run_id', a.run_id,
                'workflow_id', a.workflow_id,
                'version', a.version,
                'node_id', a.node_id,
                'message_id', a.message_id,
                'error', a.error_text,
                'reason', a.reason,
                'title', a.title
            )
        )
        """
    )
    for name in (
        "title",
        "reason",
        "error_text",
        "message_id",
        "node_id",
        "version",
        "workflow_id",
        "run_id",
    ):
        if _column_exists(AUDIT_LOGS_TABLE, name):
            op.drop_column(AUDIT_LOGS_TABLE, name)

    op.execute(
        f"""
        UPDATE {PENDING_HUMAN_ACTIONS_TABLE} p
        SET p.payload = JSON_MERGE_PATCH(
            COALESCE(p.payload, JSON_OBJECT()),
            JSON_OBJECT(
                'id', p.id,
                'nodeId', p.node_id,
                'agentId', p.agent_id,
                'status', p.status,
                'summary', p.summary,
                'actionType', p.action_type,
                'source', p.source,
                'resolved', p.resolved,
                'resolutionText', p.resolution_text,
                'resolvedAt', p.resolved_at,
                'createdAt', p.action_created_at,
                'questions', p.questions_json,
                'handoff', p.handoff_json,
                'availableActions', p.available_actions_json,
                'resolutionFiles', p.resolution_files_json
            )
        )
        """
    )
    for name in (
        "resolution_files_json",
        "available_actions_json",
        "handoff_json",
        "questions_json",
        "action_created_at",
        "resolved_at",
        "resolution_text",
        "resolved",
        "source",
        "action_type",
        "summary",
        "status",
        "agent_id",
        "node_id",
    ):
        if _column_exists(PENDING_HUMAN_ACTIONS_TABLE, name):
            op.drop_column(PENDING_HUMAN_ACTIONS_TABLE, name)

    op.execute(
        f"""
        UPDATE {MESSAGES_TABLE} m
        SET m.payload = JSON_MERGE_PATCH(
            COALESCE(m.payload, JSON_OBJECT()),
            JSON_OBJECT(
                'at', DATE_FORMAT(m.message_at, '%Y-%m-%d %H:%i'),
                'author', m.author,
                'authorRole', m.author_role
            )
        )
        """
    )
    for name in ("author_role", "author", "message_at"):
        if _column_exists(MESSAGES_TABLE, name):
            op.drop_column(MESSAGES_TABLE, name)
