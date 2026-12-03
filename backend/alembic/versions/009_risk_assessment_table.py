"""normalize risk assessment history into child rows

Revision ID: 009
Revises: 008
Create Date: 2026-05-26
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any, Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

from linli_workbench.persistence.db.models import EVENTS_TABLE, RISK_ASSESSMENTS_TABLE

revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _events_table() -> sa.TableClause:
    return sa.table(
        EVENTS_TABLE,
        sa.column("id", sa.String(64)),
        sa.column("risk_assessments", mysql.JSON()),
    )


def _risk_table() -> sa.TableClause:
    return sa.table(
        RISK_ASSESSMENTS_TABLE,
        sa.column("id", sa.String(64)),
        sa.column("event_id", sa.String(64)),
        sa.column("sort_order", sa.Integer()),
        sa.column("stage", sa.String(32)),
        sa.column("monitor_agent_id", sa.String(64)),
        sa.column("monitor_agent", sa.String(64)),
        sa.column("overall_risk_level", sa.String(16)),
        sa.column("should_block", sa.Boolean()),
        sa.column("summary", sa.Text()),
        sa.column("target", mysql.JSON()),
        sa.column("findings", mysql.JSON()),
        sa.column("required_human_actions", mysql.JSON()),
        sa.column("checked_scopes", mysql.JSON()),
        sa.column("assessed_at", sa.String(32)),
    )


def _assessment_values(event_id: str, sort_order: int, item: Any) -> dict[str, Any] | None:
    if not isinstance(item, dict) or not item.get("id"):
        return None
    return {
        "id": str(item["id"]),
        "event_id": event_id,
        "sort_order": sort_order,
        "stage": str(item.get("stage") or "task_submission"),
        "monitor_agent_id": str(item.get("monitorAgentId") or "unknown"),
        "monitor_agent": str(item.get("monitorAgent") or "risk_monitor"),
        "overall_risk_level": str(item.get("overallRiskLevel") or "none"),
        "should_block": bool(item.get("shouldBlock")),
        "summary": str(item.get("summary") or ""),
        "target": item.get("target") if isinstance(item.get("target"), dict) else {},
        "findings": item.get("findings") if isinstance(item.get("findings"), list) else [],
        "required_human_actions": (
            item.get("requiredHumanActions")
            if isinstance(item.get("requiredHumanActions"), list)
            else []
        ),
        "checked_scopes": (
            item.get("checkedScopes") if isinstance(item.get("checkedScopes"), list) else []
        ),
        "assessed_at": str(item.get("createdAt") or ""),
    }


def _decode_assessments(raw: Any) -> list[Any] | None:
    if raw is None:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return None
    return raw if isinstance(raw, list) else None


def upgrade() -> None:
    if not _table_exists(RISK_ASSESSMENTS_TABLE):
        op.create_table(
            RISK_ASSESSMENTS_TABLE,
            sa.Column("id", sa.String(64), nullable=False),
            sa.Column(
                "event_id",
                sa.String(64),
                sa.ForeignKey(f"{EVENTS_TABLE}.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("stage", sa.String(32), nullable=False),
            sa.Column("monitor_agent_id", sa.String(64), nullable=False),
            sa.Column(
                "monitor_agent", sa.String(64), nullable=False, server_default="risk_monitor"
            ),
            sa.Column("overall_risk_level", sa.String(16), nullable=False),
            sa.Column("should_block", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("target", mysql.JSON(), nullable=False),
            sa.Column("findings", mysql.JSON(), nullable=False),
            sa.Column("required_human_actions", mysql.JSON(), nullable=False),
            sa.Column("checked_scopes", mysql.JSON(), nullable=False),
            sa.Column("assessed_at", sa.String(32), nullable=False),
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
            f"ix_{RISK_ASSESSMENTS_TABLE}_event_sort",
            RISK_ASSESSMENTS_TABLE,
            ["event_id", "sort_order"],
        )
        op.create_index(
            f"ix_{RISK_ASSESSMENTS_TABLE}_level",
            RISK_ASSESSMENTS_TABLE,
            ["overall_risk_level"],
        )
        op.create_index(
            f"ix_{RISK_ASSESSMENTS_TABLE}_stage",
            RISK_ASSESSMENTS_TABLE,
            ["stage"],
        )

    bind = op.get_bind()
    events = _events_table()
    risk_rows = _risk_table()
    results = bind.execute(
        sa.select(events.c.id, events.c.risk_assessments).where(
            events.c.risk_assessments.is_not(None)
        )
    ).mappings()
    for event in results:
        assessments = _decode_assessments(event["risk_assessments"])
        if assessments is None:
            continue
        values = [
            _assessment_values(str(event["id"]), index, item)
            for index, item in enumerate(assessments)
        ]
        if any(item is None for item in values):
            continue
        for item in values:
            if item is None:
                continue
            existing = bind.execute(
                sa.select(risk_rows.c.id).where(risk_rows.c.id == item["id"]).limit(1)
            ).first()
            if existing is None:
                bind.execute(risk_rows.insert().values(**item))
        bind.execute(
            events.update().where(events.c.id == event["id"]).values(risk_assessments=sa.null())
        )


def downgrade() -> None:
    if not _table_exists(RISK_ASSESSMENTS_TABLE):
        return
    bind = op.get_bind()
    events = _events_table()
    risk_rows = _risk_table()
    restored: dict[str, list[dict[str, Any]]] = defaultdict(list)
    results = bind.execute(
        sa.select(risk_rows).order_by(risk_rows.c.event_id, risk_rows.c.sort_order)
    ).mappings()
    for row in results:
        restored[str(row["event_id"])].append(
            {
                "id": row["id"],
                "stage": row["stage"],
                "monitorAgentId": row["monitor_agent_id"],
                "monitorAgent": row["monitor_agent"],
                "overallRiskLevel": row["overall_risk_level"],
                "shouldBlock": bool(row["should_block"]),
                "summary": row["summary"],
                "target": row["target"] or {},
                "findings": row["findings"] or [],
                "requiredHumanActions": row["required_human_actions"] or [],
                "checkedScopes": row["checked_scopes"] or [],
                "createdAt": row["assessed_at"],
                "type": "risk_assessment",
            }
        )
    for event_id, assessments in restored.items():
        bind.execute(
            events.update().where(events.c.id == event_id).values(risk_assessments=assessments)
        )
    op.drop_table(RISK_ASSESSMENTS_TABLE)
