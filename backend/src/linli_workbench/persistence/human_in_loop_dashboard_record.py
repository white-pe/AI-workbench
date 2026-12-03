from __future__ import annotations

from dataclasses import dataclass, field

from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import MessageAgent, MessageUserText


@dataclass
class MentionMessageSlice:
    id: str
    kind: str
    has_user_mention: bool


@dataclass
class HumanInLoopDashboardRecord:
    event_id: str
    pending_human_actions: list[dict] = field(default_factory=list)
    audit_logs: list[AuditLogRecord] = field(default_factory=list)
    participant_user_ids: list[int] = field(default_factory=list)
    mention_messages: list[MentionMessageSlice] = field(default_factory=list)


def _message_has_user_mention(message: MessageUserText | MessageAgent) -> bool:
    mentions = getattr(message, "mentions", None) or []
    return any(getattr(m, "target_kind", None) == "user" or getattr(m, "targetKind", None) == "user" for m in mentions)


def human_in_loop_dashboard_record_from_event(record: EventRecord) -> HumanInLoopDashboardRecord:
    slices: list[MentionMessageSlice] = []
    for message in record.messages:
        if isinstance(message, MessageUserText):
            kind = "user"
        elif isinstance(message, MessageAgent):
            kind = "agent"
        else:
            continue
        slices.append(
            MentionMessageSlice(
                id=message.id,
                kind=kind,
                has_user_mention=_message_has_user_mention(message),
            )
        )
    return HumanInLoopDashboardRecord(
        event_id=record.summary.id,
        pending_human_actions=list(record.pending_human_actions),
        audit_logs=list(record.audit_logs),
        participant_user_ids=list(record.participant_user_ids),
        mention_messages=slices,
    )
