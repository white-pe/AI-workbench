from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, time

from linli_workbench.persistence.human_in_loop_dashboard_record import HumanInLoopDashboardRecord
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.schemas.dashboard import (
    DashboardHumanInLoopBacklogTrend,
    DashboardHumanInLoopBacklogTrendPoint,
    DashboardHumanInLoopCollaborationStats,
    DashboardHumanInLoopGuidanceStats,
    DashboardHumanInLoopGuidanceTotals,
    DashboardHumanInLoopGuidanceWindowCounts,
    DashboardHumanInLoopHumanConfirmationStats,
    DashboardHumanInLoopHumanConfirmationTotals,
    DashboardHumanInLoopHumanConfirmationWindowCounts,
    DashboardHumanInLoopPendingBreakdown,
    DashboardHumanInLoopPendingBreakdownSlice,
    DashboardHumanInLoopPendingTotals,
    DashboardHumanInLoopResolutionDuration,
    DashboardHumanInLoopSnapshot,
    DashboardOverviewBreakdownItem,
)
from linli_workbench.services.dashboard_agent_health import parse_dashboard_datetime

AUDIT_USER_GUIDANCE_QUEUED = "workflow.user_guidance_queued"
AUDIT_USER_GUIDANCE_DELIVERED = "workflow.user_guidance_delivered"
AUDIT_NODE_RESUMED_WITH_GUIDANCE = "workflow.node_resumed_with_guidance"
AUDIT_EMAIL_SENT = "human_confirmation.email_sent"
AUDIT_EMAIL_SKIPPED = "human_confirmation.email_skipped"
AUDIT_EMAIL_FAILED = "human_confirmation.email_failed"

PENDING_STATUS_KEYS = ("OK", "NEED_HUMAN", "BLOCKED", "FAILED", "other")
TIME_WINDOW_KEYS = ("today", "thisWeek", "thisMonth", "recent7Days", "recent30Days")
PENDING_OVERDUE_HOURS = 24


@dataclass
class _CalendarWindows:
    today: tuple[date, date]
    this_week: tuple[date, date]
    this_month: tuple[date, date]
    recent_7: tuple[date, date]
    recent_30: tuple[date, date]


@dataclass
class _PendingActionView:
    event_id: str
    resolved: bool
    status: str
    action_type: str
    source: str
    created_at: datetime | None
    resolved_at: datetime | None
    has_resolution_files: bool


def _calendar_windows(today: date) -> _CalendarWindows:
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    return _CalendarWindows(
        today=(today, today),
        this_week=(week_start, today),
        this_month=(month_start, today),
        recent_7=(today - timedelta(days=6), today),
        recent_30=(today - timedelta(days=29), today),
    )


def _date_in_window(value: date, window: tuple[date, date]) -> bool:
    start, end = window
    return start <= value <= end


def _windows_for_date(value: date, windows: _CalendarWindows) -> list[str]:
    keys: list[str] = []
    if _date_in_window(value, windows.today):
        keys.append("today")
    if _date_in_window(value, windows.this_week):
        keys.append("thisWeek")
    if _date_in_window(value, windows.this_month):
        keys.append("thisMonth")
    if _date_in_window(value, windows.recent_7):
        keys.append("recent7Days")
    if _date_in_window(value, windows.recent_30):
        keys.append("recent30Days")
    return keys


def _percentile(sorted_values: list[int], ratio: float) -> int | None:
    if not sorted_values:
        return None
    index = max(0, min(len(sorted_values) - 1, int(round((len(sorted_values) - 1) * ratio))))
    return sorted_values[index]


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator, 4)


def _normalize_status(raw: str | None) -> str:
    value = (raw or "").strip().upper()
    if value in ("OK", "NEED_HUMAN", "BLOCKED", "FAILED"):
        return value
    return "other"


def _pending_views(records: list[HumanInLoopDashboardRecord]) -> list[_PendingActionView]:
    views: list[_PendingActionView] = []
    for record in records:
        for action in record.pending_human_actions:
            files = action.get("resolutionFiles") or []
            views.append(
                _PendingActionView(
                    event_id=record.event_id,
                    resolved=bool(action.get("resolved")),
                    status=_normalize_status(action.get("status")),
                    action_type=(action.get("actionType") or "confirm").strip() or "confirm",
                    source=(action.get("source") or "agent_result").strip() or "agent_result",
                    created_at=parse_dashboard_datetime(action.get("createdAt")),
                    resolved_at=parse_dashboard_datetime(action.get("resolvedAt")),
                    has_resolution_files=bool(files),
                )
            )
    return views


def _breakdown_items(
    counts: dict[str, int],
    *,
    status_order: bool = False,
) -> list[DashboardOverviewBreakdownItem]:
    if status_order:
        ordered_keys = [k for k in PENDING_STATUS_KEYS if counts.get(k, 0) > 0]
    else:
        ordered_keys = sorted(counts.keys(), key=lambda k: (-counts[k], k))
    return [
        DashboardOverviewBreakdownItem(id=key, label=key, count=counts[key])
        for key in ordered_keys
    ]


def _build_breakdown_slice(actions: list[_PendingActionView]) -> DashboardHumanInLoopPendingBreakdownSlice:
    status_counts: dict[str, int] = defaultdict(int)
    action_type_counts: dict[str, int] = defaultdict(int)
    source_counts: dict[str, int] = defaultdict(int)
    for action in actions:
        status_counts[action.status] += 1
        action_type_counts[action.action_type] += 1
        source_counts[action.source] += 1
    return DashboardHumanInLoopPendingBreakdownSlice(
        byStatus=_breakdown_items(status_counts, status_order=True),
        byActionType=_breakdown_items(action_type_counts),
        bySource=_breakdown_items(source_counts),
    )


def _resolution_durations(actions: list[_PendingActionView]) -> list[int]:
    durations: list[int] = []
    for action in actions:
        if not action.resolved:
            continue
        if action.created_at is None or action.resolved_at is None:
            continue
        if action.resolved_at < action.created_at:
            continue
        durations.append(int((action.resolved_at - action.created_at).total_seconds()))
    return durations


def _end_of_day(dt: date) -> datetime:
    return datetime.combine(dt, time(23, 59, 59))


def _build_backlog_trend(
    actions: list[_PendingActionView],
    *,
    start: date,
    end: date,
) -> list[DashboardHumanInLoopBacklogTrendPoint]:
    points: list[DashboardHumanInLoopBacklogTrendPoint] = []
    day = start
    while day <= end:
        created_count = sum(
            1
            for action in actions
            if action.created_at is not None and action.created_at.date() == day
        )
        eod = _end_of_day(day)
        open_count = sum(
            1
            for action in actions
            if action.created_at is not None
            and action.created_at <= eod
            and (not action.resolved or (action.resolved_at is not None and action.resolved_at > eod))
        )
        points.append(
            DashboardHumanInLoopBacklogTrendPoint(
                date=day.isoformat(),
                createdCount=created_count,
                openEndOfDay=open_count,
            )
        )
        day += timedelta(days=1)
    return points


def build_human_in_loop_snapshot(
    records: list[HumanInLoopDashboardRecord],
    *,
    scope_event_count: int,
    today: date | None = None,
    overdue_hours: int = PENDING_OVERDUE_HOURS,
) -> DashboardHumanInLoopSnapshot:
    today = today or datetime.now().date()
    windows = _calendar_windows(today)
    now = datetime.now()
    overdue_delta = timedelta(hours=overdue_hours)

    all_actions = _pending_views(records)
    unresolved_actions = [action for action in all_actions if not action.resolved]
    resolved_count = sum(1 for action in all_actions if action.resolved)
    unresolved_count = len(unresolved_actions)
    total_pending = len(all_actions)

    overdue_count = sum(
        1
        for action in unresolved_actions
        if action.created_at is not None and (now - action.created_at) > overdue_delta
    )
    with_files = sum(1 for action in all_actions if action.has_resolution_files)

    durations = sorted(_resolution_durations(all_actions))
    avg_duration = round(sum(durations) / len(durations)) if durations else None

    guidance_totals = {"queued": 0, "delivered": 0, "resumed": 0}
    guidance_windows: dict[str, dict[str, int]] = {
        key: {"queued": 0, "delivered": 0, "resumed": 0} for key in TIME_WINDOW_KEYS
    }
    confirmation_totals = {"sent": 0, "skipped": 0, "failed": 0}
    confirmation_windows: dict[str, dict[str, int]] = {
        key: {"sent": 0, "skipped": 0, "failed": 0} for key in TIME_WINDOW_KEYS
    }

    collaborator_ids: set[int] = set()
    participant_rows = 0
    mention_count = 0

    for record in records:
        for uid in record.participant_user_ids:
            collaborator_ids.add(int(uid))
            participant_rows += 1
        for message in record.mention_messages:
            if message.has_user_mention:
                mention_count += 1
        for log in record.audit_logs:
            at_dt = parse_dashboard_datetime(log.at)
            window_keys = _windows_for_date(at_dt.date(), windows) if at_dt else []
            if log.action == AUDIT_USER_GUIDANCE_QUEUED:
                guidance_totals["queued"] += 1
                for key in window_keys:
                    guidance_windows[key]["queued"] += 1
            elif log.action == AUDIT_USER_GUIDANCE_DELIVERED:
                guidance_totals["delivered"] += 1
                for key in window_keys:
                    guidance_windows[key]["delivered"] += 1
            elif log.action == AUDIT_NODE_RESUMED_WITH_GUIDANCE:
                guidance_totals["resumed"] += 1
                for key in window_keys:
                    guidance_windows[key]["resumed"] += 1
            elif log.action == AUDIT_EMAIL_SENT:
                confirmation_totals["sent"] += 1
                for key in window_keys:
                    confirmation_windows[key]["sent"] += 1
            elif log.action == AUDIT_EMAIL_SKIPPED:
                confirmation_totals["skipped"] += 1
                for key in window_keys:
                    confirmation_windows[key]["skipped"] += 1
            elif log.action == AUDIT_EMAIL_FAILED:
                confirmation_totals["failed"] += 1
                for key in window_keys:
                    confirmation_windows[key]["failed"] += 1

    recent_7_start, recent_7_end = windows.recent_7
    recent_30_start, recent_30_end = windows.recent_30

    return DashboardHumanInLoopSnapshot(
        scopeEventCount=scope_event_count,
        overdueHours=overdue_hours,
        pendingTotals=DashboardHumanInLoopPendingTotals(
            unresolved=unresolved_count,
            resolved=resolved_count,
            resolutionRate=_rate(resolved_count, total_pending),
            overdueUnresolved=overdue_count,
            withResolutionFiles=with_files,
            averagePerEvent=_rate(total_pending, scope_event_count)
            if scope_event_count > 0
            else None,
        ),
        pendingBreakdown=DashboardHumanInLoopPendingBreakdown(
            unresolved=_build_breakdown_slice(unresolved_actions),
            all=_build_breakdown_slice(all_actions),
        ),
        resolutionDuration=DashboardHumanInLoopResolutionDuration(
            averageSeconds=avg_duration,
            p90Seconds=_percentile(durations, 0.9),
        ),
        pendingBacklogTrend=DashboardHumanInLoopBacklogTrend(
            recent7Days=_build_backlog_trend(
                all_actions, start=recent_7_start, end=recent_7_end
            ),
            recent30Days=_build_backlog_trend(
                all_actions, start=recent_30_start, end=recent_30_end
            ),
        ),
        userGuidance=DashboardHumanInLoopGuidanceStats(
            totals=DashboardHumanInLoopGuidanceTotals(
                queued=guidance_totals["queued"],
                delivered=guidance_totals["delivered"],
                resumedWithGuidance=guidance_totals["resumed"],
            ),
            timeWindow={
                key: DashboardHumanInLoopGuidanceWindowCounts(
                    queued=guidance_windows[key]["queued"],
                    delivered=guidance_windows[key]["delivered"],
                    resumedWithGuidance=guidance_windows[key]["resumed"],
                )
                for key in TIME_WINDOW_KEYS
            },
        ),
        humanConfirmation=DashboardHumanInLoopHumanConfirmationStats(
            totals=DashboardHumanInLoopHumanConfirmationTotals(
                emailsSent=confirmation_totals["sent"],
                emailsSkipped=confirmation_totals["skipped"],
                emailsFailed=confirmation_totals["failed"],
            ),
            timeWindow={
                key: DashboardHumanInLoopHumanConfirmationWindowCounts(
                    emailsSent=confirmation_windows[key]["sent"],
                    emailsSkipped=confirmation_windows[key]["skipped"],
                    emailsFailed=confirmation_windows[key]["failed"],
                )
                for key in TIME_WINDOW_KEYS
            },
        ),
        collaboration=DashboardHumanInLoopCollaborationStats(
            distinctCollaboratorUsers=len(collaborator_ids),
            averageCollaboratorsPerEvent=_rate(participant_rows, scope_event_count)
            if scope_event_count > 0
            else None,
            userMentionMessageCount=mention_count,
        ),
        generatedAt=now_datetime(),
    )
