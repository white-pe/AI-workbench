from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from linli_workbench.persistence.db.datetime_codec import (
    api_str_to_dt,
    api_str_to_dt_required,
    dt_to_api_str,
)

# Keys stored on MessageRow columns or PK/kind — omitted from JSON payload.
MESSAGE_ROW_KEYS = frozenset(
    {"id", "kind", "at", "author", "authorRole", "author_role"}
)

# PendingHumanAction scalar fields (camelCase API <-> snake_case column).
_PENDING_SCALAR_MAP: tuple[tuple[str, str], ...] = (
    ("nodeId", "node_id"),
    ("agentId", "agent_id"),
    ("status", "status"),
    ("summary", "summary"),
    ("actionType", "action_type"),
    ("source", "source"),
    ("resolved", "resolved"),
    ("resolutionText", "resolution_text"),
    ("resolvedAt", "resolved_at"),
    ("createdAt", "action_created_at"),
)

_PENDING_JSON_KEYS = frozenset(
    {"questions", "handoff", "availableActions", "resolutionFiles"}
)

# Audit log payload keys promoted to columns (removed from JSON on write).
_AUDIT_PROMOTED_KEYS = frozenset(
    {
        "run_id",
        "workflow_id",
        "version",
        "node_id",
        "message_id",
        "error",
        "reason",
        "title",
    }
)

_TIME_ONLY_RE = re.compile(r"^\d{1,2}:\d{2}$")


def message_at_to_dt(value: str | None, *, event_fallback: str) -> datetime:
    """Parse API message `at` (full datetime or HH:MM on event day)."""
    if value and str(value).strip():
        text = str(value).strip()
        parsed = api_str_to_dt(text)
        if parsed is not None:
            return parsed
        if _TIME_ONLY_RE.match(text):
            base = api_str_to_dt_required(event_fallback)
            hour, minute = text.split(":", 1)
            return base.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
    return api_str_to_dt_required(event_fallback)


def message_at_to_api(dt: datetime | None, *, payload_fallback: dict | None = None) -> str:
    """Restore API `at`; prefer legacy payload string when column unset."""
    if dt is not None:
        return dt_to_api_str(dt)
    if payload_fallback:
        legacy = payload_fallback.get("at")
        if legacy:
            return str(legacy)
    return dt_to_api_str(None)


def slim_message_payload(raw: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in raw.items() if k not in MESSAGE_ROW_KEYS}


def merge_message_row_dict(row: Any) -> dict[str, Any]:
    """Build dict for parse_messages from MessageRow + slim payload."""
    payload = dict(row.payload or {})
    at = message_at_to_api(getattr(row, "message_at", None), payload_fallback=payload)
    merged: dict[str, Any] = {
        **payload,
        "id": row.id,
        "kind": row.kind,
        "at": at,
        "author": row.author,
    }
    if row.author_role is not None:
        merged["authorRole"] = row.author_role
    elif "authorRole" in payload:
        merged["authorRole"] = payload["authorRole"]
    return merged


_PENDING_API_SCALAR_KEYS = frozenset(key for key, _ in _PENDING_SCALAR_MAP)


def pending_action_to_row_fields(action: dict[str, Any]) -> dict[str, Any]:
    extra = {
        k: v
        for k, v in action.items()
        if k not in _PENDING_API_SCALAR_KEYS and k not in _PENDING_JSON_KEYS and k != "id"
    }
    fields: dict[str, Any] = {
        "node_id": action.get("nodeId"),
        "agent_id": action.get("agentId"),
        "status": action.get("status"),
        "summary": action.get("summary") or "",
        "action_type": action.get("actionType") or "confirm",
        "source": action.get("source") or "agent_result",
        "resolved": bool(action.get("resolved", False)),
        "resolution_text": action.get("resolutionText"),
        "resolved_at": action.get("resolvedAt"),
        "action_created_at": action.get("createdAt"),
        "questions_json": action.get("questions") or [],
        "handoff_json": action.get("handoff") or {},
        "available_actions_json": action.get("availableActions") or [],
        "resolution_files_json": action.get("resolutionFiles") or [],
        "payload": extra,
    }
    return fields


def pending_row_to_action(row: Any) -> dict[str, Any]:
    extra = dict(row.payload or {})
    handoff = row.handoff_json if row.handoff_json is not None else {}
    result: dict[str, Any] = {
        "id": row.id,
        "nodeId": row.node_id,
        "agentId": row.agent_id,
        "status": row.status,
        "summary": row.summary or "",
        "actionType": row.action_type or "confirm",
        "source": row.source or "agent_result",
        "resolved": row.resolved,
        "resolutionText": row.resolution_text,
        "resolvedAt": row.resolved_at,
        "createdAt": row.action_created_at,
        "questions": row.questions_json or [],
        "handoff": handoff,
        "availableActions": row.available_actions_json or [],
        "resolutionFiles": row.resolution_files_json or [],
        **extra,
    }
    return result


def audit_log_to_row_fields(payload: dict[str, Any]) -> dict[str, Any]:
    data = dict(payload or {})
    version_raw = data.pop("version", None)
    version: int | None = None
    if version_raw is not None:
        try:
            version = int(version_raw)
        except (TypeError, ValueError):
            pass
    extra = {k: v for k, v in data.items() if k not in _AUDIT_PROMOTED_KEYS}
    return {
        "run_id": _str_or_none(data.get("run_id")),
        "workflow_id": _str_or_none(data.get("workflow_id")),
        "version": version,
        "node_id": _str_or_none(data.get("node_id")),
        "message_id": _str_or_none(data.get("message_id")),
        "error_text": _str_or_none(data.get("error")),
        "reason": _str_or_none(data.get("reason")),
        "title": _str_or_none(data.get("title")),
        "payload": extra,
    }


def audit_row_to_payload(row: Any) -> dict[str, Any]:
    merged: dict[str, Any] = dict(row.payload or {})
    if row.run_id:
        merged["run_id"] = row.run_id
    if row.workflow_id:
        merged["workflow_id"] = row.workflow_id
    if row.version is not None:
        merged["version"] = row.version
    if row.node_id:
        merged["node_id"] = row.node_id
    if row.message_id:
        merged["message_id"] = row.message_id
    if row.error_text:
        merged["error"] = row.error_text
    if row.reason:
        merged["reason"] = row.reason
    if row.title:
        merged["title"] = row.title
    return merged


def _str_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
