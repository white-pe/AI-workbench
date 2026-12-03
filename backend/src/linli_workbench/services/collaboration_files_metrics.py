from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from linli_workbench.persistence.collaboration_files_dashboard_record import (
    CollaborationFilesDashboardRecord,
)
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.schemas.dashboard import (
    DashboardCollaborationFilesCollaborationAudit,
    DashboardCollaborationFilesFileTotals,
    DashboardCollaborationFilesMessageActivity,
    DashboardCollaborationFilesMessageTotals,
    DashboardCollaborationFilesMessageTrend,
    DashboardCollaborationFilesMessageTrendPoint,
    DashboardCollaborationFilesNotificationStats,
    DashboardCollaborationFilesSnapshot,
    DashboardOverviewBreakdownItem,
)

AUDIT_EVENT_RENAMED = "event.renamed"
AUDIT_MANAGER_CLARIFICATION = "manager.clarification_requested"

LARGE_FILE_THRESHOLD_BYTES = 10 * 1024 * 1024

KNOWN_FILE_EXTS = frozenset({"doc", "pdf", "ppt", "xls", "txt"})

MESSAGE_KIND_LABELS = {
    "user_text": "用户消息",
    "agent": "Agent 消息",
    "planning": "规划消息",
}

NOTIFICATION_KIND_LABELS = {
    "human_action_required": "待人工处理",
    "event_invited": "协作邀请",
    "message_mention": "@ 提及",
}

EMAIL_STATUS_LABELS = {
    "sent": "已发送",
    "skipped": "未发送",
    "failed": "发送失败",
}


@dataclass
class CollaborationNotificationSlice:
    kind: str
    email_status: str
    read: bool


def _normalize_message_kind(kind: str) -> str:
    if kind == "user":
        return "user_text"
    return kind


def _breakdown_items(
    counter: Counter[str],
    *,
    labels: dict[str, str],
    sort_keys: tuple[str, ...] | None = None,
) -> list[DashboardOverviewBreakdownItem]:
    keys = sort_keys if sort_keys is not None else tuple(sorted(counter.keys()))
    items: list[DashboardOverviewBreakdownItem] = []
    for key in keys:
        count = counter.get(key, 0)
        if count <= 0 and key not in counter:
            continue
        if count <= 0:
            continue
        items.append(
            DashboardOverviewBreakdownItem(
                id=key,
                label=labels.get(key, key),
                count=count,
            )
        )
    for key, count in sorted(counter.items()):
        if key in keys or count <= 0:
            continue
        items.append(
            DashboardOverviewBreakdownItem(
                id=key,
                label=labels.get(key, key),
                count=count,
            )
        )
    return items


def _normalize_file_ext(ext: str) -> str:
    lowered = (ext or "other").lower()
    return lowered if lowered in KNOWN_FILE_EXTS else "other"


def _ext_label(ext_id: str) -> str:
    return {
        "doc": "DOC",
        "pdf": "PDF",
        "ppt": "PPT",
        "xls": "XLS",
        "txt": "TXT",
        "other": "其它",
    }.get(ext_id, ext_id.upper())


def _build_message_trend_points(
    daily: Counter[date],
    *,
    start: date,
    end: date,
) -> list[DashboardCollaborationFilesMessageTrendPoint]:
    points: list[DashboardCollaborationFilesMessageTrendPoint] = []
    day = start
    while day <= end:
        points.append(
            DashboardCollaborationFilesMessageTrendPoint(
                date=day.isoformat(),
                messageCount=daily.get(day, 0),
            )
        )
        day += timedelta(days=1)
    return points


def build_collaboration_files_snapshot(
    records: list[CollaborationFilesDashboardRecord],
    *,
    scope_event_count: int,
    notifications: list[CollaborationNotificationSlice],
    today: date | None = None,
) -> DashboardCollaborationFilesSnapshot:
    today = today or datetime.now().date()
    recent_7_start = today - timedelta(days=6)
    recent_30_start = today - timedelta(days=29)
    active_start = today - timedelta(days=6)

    kind_counter: Counter[str] = Counter()
    daily_messages: Counter[date] = Counter()
    active_event_ids: set[str] = set()

    file_count = 0
    staged_file_count = 0
    total_bytes = 0
    large_file_count = 0
    ext_counter: Counter[str] = Counter()
    source_counter: Counter[str] = Counter()

    event_rename_count = 0
    manager_clarification_count = 0

    for record in records:
        staged_file_count += record.staged_file_count
        for log in record.audit_logs:
            if log.action == AUDIT_EVENT_RENAMED:
                event_rename_count += 1
            elif log.action == AUDIT_MANAGER_CLARIFICATION:
                manager_clarification_count += 1

        for message in record.messages:
            kind = _normalize_message_kind(message.kind)
            if kind == "summary":
                continue
            kind_counter[kind] += 1
            if message.message_at is not None:
                day = message.message_at.date()
                if recent_30_start <= day <= today:
                    daily_messages[day] += 1
                if active_start <= day <= today:
                    active_event_ids.add(record.event_id)

        for file_item in record.files:
            file_count += 1
            if file_item.byte_size is not None:
                total_bytes += file_item.byte_size
                if file_item.byte_size > LARGE_FILE_THRESHOLD_BYTES:
                    large_file_count += 1
            ext_counter[_normalize_file_ext(file_item.ext)] += 1
            source_counter[file_item.source or "upload"] += 1

    total_messages = sum(kind_counter.values())
    scope_denominator = scope_event_count if scope_event_count > 0 else 0
    average_messages = (
        total_messages / scope_denominator if scope_denominator > 0 else 0.0
    )
    average_files = file_count / scope_denominator if scope_denominator > 0 else 0.0

    notification_total = len(notifications)
    notification_unread = sum(1 for item in notifications if not item.read)
    read_rate = (
        (notification_total - notification_unread) / notification_total
        if notification_total > 0
        else 0.0
    )
    notification_kind_counter = Counter(item.kind for item in notifications)
    notification_email_counter = Counter(item.email_status for item in notifications)

    ext_labels = {key: _ext_label(key) for key in ext_counter}
    source_labels = {
        "upload": "用户上传",
        "artifact": "交付物",
        "generated": "生成物",
    }

    return DashboardCollaborationFilesSnapshot(
        scopeEventCount=scope_event_count,
        messageTotals=DashboardCollaborationFilesMessageTotals(
            totalCount=total_messages,
            userTextCount=kind_counter.get("user_text", 0),
            agentCount=kind_counter.get("agent", 0),
            planningCount=kind_counter.get("planning", 0),
        ),
        messageKindBreakdown=_breakdown_items(
            kind_counter,
            labels=MESSAGE_KIND_LABELS,
            sort_keys=("user_text", "agent", "planning"),
        ),
        messageTrend=DashboardCollaborationFilesMessageTrend(
            recent7Days=_build_message_trend_points(
                daily_messages, start=recent_7_start, end=today
            ),
            recent30Days=_build_message_trend_points(
                daily_messages, start=recent_30_start, end=today
            ),
        ),
        messageActivity=DashboardCollaborationFilesMessageActivity(
            averageMessagesPerEvent=round(average_messages, 2),
            activeConversationEventCount=len(active_event_ids),
        ),
        fileTotals=DashboardCollaborationFilesFileTotals(
            fileCount=file_count,
            stagedFileCount=staged_file_count,
            totalBytes=total_bytes,
            averageFilesPerEvent=round(average_files, 2),
            largeFileCount=large_file_count,
            largeFileThresholdBytes=LARGE_FILE_THRESHOLD_BYTES,
        ),
        fileExtBreakdown=_breakdown_items(
            ext_counter,
            labels=ext_labels,
            sort_keys=("pdf", "xls", "doc", "ppt", "txt", "other"),
        ),
        fileSourceBreakdown=_breakdown_items(
            source_counter,
            labels=source_labels,
            sort_keys=("upload", "artifact", "generated"),
        ),
        notificationStats=DashboardCollaborationFilesNotificationStats(
            totalCount=notification_total,
            unreadCount=notification_unread,
            readRate=round(read_rate, 4),
        ),
        notificationKindBreakdown=_breakdown_items(
            notification_kind_counter,
            labels=NOTIFICATION_KIND_LABELS,
            sort_keys=tuple(NOTIFICATION_KIND_LABELS.keys()),
        ),
        notificationEmailStatusBreakdown=_breakdown_items(
            notification_email_counter,
            labels=EMAIL_STATUS_LABELS,
            sort_keys=("sent", "skipped", "failed"),
        ),
        collaborationAudit=DashboardCollaborationFilesCollaborationAudit(
            eventRenameCount=event_rename_count,
            managerClarificationCount=manager_clarification_count,
        ),
        generatedAt=now_datetime(),
    )
