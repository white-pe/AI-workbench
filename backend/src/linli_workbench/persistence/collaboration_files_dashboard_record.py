from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import FileItem, Message
from linli_workbench.services.dashboard_agent_health import parse_dashboard_datetime


@dataclass
class MessageDashboardSlice:
    id: str
    kind: str
    message_at: datetime | None


@dataclass
class FileDashboardSlice:
    file_id: str
    ext: str
    source: str
    byte_size: int | None


@dataclass
class CollaborationFilesDashboardRecord:
    event_id: str
    messages: list[MessageDashboardSlice] = field(default_factory=list)
    files: list[FileDashboardSlice] = field(default_factory=list)
    staged_file_count: int = 0
    audit_logs: list[AuditLogRecord] = field(default_factory=list)


def _message_slice(message: Message) -> MessageDashboardSlice | None:
    kind = getattr(message, "kind", None)
    if kind == "summary":
        return None
    at_raw = getattr(message, "at", None)
    return MessageDashboardSlice(
        id=message.id,
        kind=str(kind or "user_text"),
        message_at=parse_dashboard_datetime(at_raw) if at_raw else None,
    )


def _file_slice(file_item: FileItem) -> FileDashboardSlice:
    return FileDashboardSlice(
        file_id=file_item.id,
        ext=(file_item.ext or "other").lower(),
        source=file_item.source or "upload",
        byte_size=file_item.byteSize,
    )


def collaboration_files_dashboard_record_from_event(
    record: EventRecord,
) -> CollaborationFilesDashboardRecord:
    messages: list[MessageDashboardSlice] = []
    for message in record.messages:
        slice_ = _message_slice(message)
        if slice_ is not None:
            messages.append(slice_)
    return CollaborationFilesDashboardRecord(
        event_id=record.summary.id,
        messages=messages,
        files=[_file_slice(item) for item in record.files],
        staged_file_count=len(record.staged_files),
        audit_logs=list(record.audit_logs),
    )
