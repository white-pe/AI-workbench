"""Protocol / converter audit classification for dashboards and logging."""

from __future__ import annotations

from typing import Literal

from linli_workbench.domain.workflow_spec import AuditLogRecord

AUDIT_RISK_PROTOCOL_PARSE_FAILED = "risk_monitor.protocol_parse_failed"
AUDIT_PLANNING_BLOCKED_BY_RISK = "workflow.planning_blocked_by_risk"
AUDIT_PROTOCOL_PARSE_FAILED = "workflow.protocol_parse_failed"
AUDIT_CONVERTER_TIMEOUT = "workflow.converter_timeout"
AUDIT_CONVERTER_MANAGER_MISSING = "workflow.converter_manager_missing"
AUDIT_CONVERTER_CONTEXT_TRUNCATED = "workflow.converter_context_truncated"

ProtocolAuditBucket = Literal[
    "manager_planning",
    "manager_converter",
    "other",
]


def classify_protocol_audit(log: AuditLogRecord) -> ProtocolAuditBucket:
    action = log.action or ""
    payload = log.payload if isinstance(log.payload, dict) else {}
    stage = str(payload.get("stage") or "worker")

    if action in (AUDIT_RISK_PROTOCOL_PARSE_FAILED, AUDIT_PLANNING_BLOCKED_BY_RISK):
        return "manager_planning"

    if action in (
        AUDIT_CONVERTER_TIMEOUT,
        AUDIT_CONVERTER_MANAGER_MISSING,
        AUDIT_CONVERTER_CONTEXT_TRUNCATED,
    ):
        return "manager_converter"

    if action == AUDIT_PROTOCOL_PARSE_FAILED:
        if stage == "converter":
            return "manager_converter"
        return "other"

    return "other"


def is_converter_stage_protocol_parse_failed(log: AuditLogRecord) -> bool:
    if log.action != AUDIT_PROTOCOL_PARSE_FAILED:
        return False
    payload = log.payload if isinstance(log.payload, dict) else {}
    return str(payload.get("stage") or "") == "converter"
