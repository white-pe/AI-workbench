from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from statistics import median

from linli_workbench.domain.protocol_observability import (
    AUDIT_CONVERTER_CONTEXT_TRUNCATED,
    AUDIT_CONVERTER_MANAGER_MISSING,
    AUDIT_CONVERTER_TIMEOUT,
    AUDIT_PLANNING_BLOCKED_BY_RISK,
    AUDIT_PROTOCOL_PARSE_FAILED,
    AUDIT_RISK_PROTOCOL_PARSE_FAILED,
    classify_protocol_audit,
)
from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import AuditLogRecord, WorkflowRunRecord
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.persistence.workflow_dashboard_record import WorkflowDashboardRecord
from linli_workbench.services.dashboard_display_labels import DashboardLabelResolver
from linli_workbench.schemas.dashboard import (
    DashboardOverviewBreakdownItem,
    DashboardOverviewDurationStats,
    DashboardWorkflowAcceptanceStats,
    DashboardWorkflowAuditCounts,
    DashboardWorkflowDurationPercentiles,
    DashboardWorkflowEdgeKindRates,
    DashboardWorkflowExecutionSnapshot,
    DashboardWorkflowNodeStateCounts,
    DashboardWorkflowNodeStats,
    DashboardProtocolParseBreakdown,
    DashboardWorkflowPlanningStats,
    DashboardWorkflowQualityStats,
    DashboardWorkflowRunStats,
    DashboardWorkflowRunStatusItem,
    DashboardWorkflowRunWindowSummary,
    DashboardWorkflowTimeWindowAuditCounts,
)
from linli_workbench.schemas.workbench import WorkflowStep


def _parse_datetime(value: str) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None

HIGH_RESUME_THRESHOLD = 3
TOP_BREAKDOWN_LIMIT = 10

RUN_STATUSES = ("pending", "running", "paused", "completed", "failed", "cancelled")
TERMINAL_RUN_STATUSES = ("completed", "failed", "cancelled")

AUDIT_DRAFT_CREATED = "workflow.draft_created"
AUDIT_DRAFT_FAILED = "workflow.draft_failed"
AUDIT_PLANNING_BLOCKED = AUDIT_PLANNING_BLOCKED_BY_RISK
AUDIT_WORKFLOW_COMPLETED = "workflow.completed"
AUDIT_WORKFLOW_FAILED = "workflow.failed"
AUDIT_WORKFLOW_PAUSED = "workflow.paused"
AUDIT_EXECUTION_CANCELLED = "execution.cancelled"
AUDIT_ROUTING_FALLBACK = "workflow.routing_deprecated_fallback"
AUDIT_EVENT_ACCEPTED = "event.accepted"

NODE_FAILURE_ACTIONS = frozenset(
    {
        AUDIT_WORKFLOW_FAILED,
        AUDIT_PROTOCOL_PARSE_FAILED,
        AUDIT_PLANNING_BLOCKED,
    }
)

TIME_WINDOW_KEYS = ("today", "thisWeek", "thisMonth", "recent7Days", "recent30Days")


@dataclass
class _CalendarWindows:
    today: tuple[date, date]
    this_week: tuple[date, date]
    this_month: tuple[date, date]
    recent_7: tuple[date, date]
    recent_30: tuple[date, date]


@dataclass
class _RunAccumulator:
    total: int = 0
    by_status: dict[str, int] = field(default_factory=lambda: {s: 0 for s in RUN_STATUSES})
    duration_seconds: list[int] = field(default_factory=list)
    resume_counts: list[int] = field(default_factory=list)
    window_totals: dict[str, int] = field(default_factory=lambda: {k: 0 for k in TIME_WINDOW_KEYS})
    window_completed: dict[str, int] = field(default_factory=lambda: {k: 0 for k in TIME_WINDOW_KEYS})
    window_failed: dict[str, int] = field(default_factory=lambda: {k: 0 for k in TIME_WINDOW_KEYS})


@dataclass
class _ProtocolParseBreakdownAccumulator:
    planning_risk: int = 0
    converter: int = 0
    converter_timeout: int = 0
    converter_manager_missing: int = 0
    converter_context_truncated: int = 0


@dataclass
class _AuditAccumulator:
    counts: dict[str, int] = field(default_factory=dict)
    window_counts: dict[str, dict[str, int]] = field(
        default_factory=lambda: {k: defaultdict(int) for k in TIME_WINDOW_KEYS}
    )
    protocol_parse_breakdown: _ProtocolParseBreakdownAccumulator = field(
        default_factory=_ProtocolParseBreakdownAccumulator
    )


def build_workflow_execution_snapshot(
    records: list[WorkflowDashboardRecord],
    *,
    today: date | None = None,
) -> DashboardWorkflowExecutionSnapshot:
    today = today or datetime.now().date()
    label_resolver = DashboardLabelResolver()
    windows = _calendar_windows(today)
    run_acc = _RunAccumulator()
    audit_acc = _AuditAccumulator()
    high_resume_events: set[str] = set()
    spec_versions_by_workflow: dict[str, set[int]] = defaultdict(set)
    step_states = {"done": 0, "active": 0, "pending": 0, "skipped": 0}
    step_durations: list[int] = []
    step_duration_by_agent: dict[str, list[int]] = defaultdict(list)
    node_failures: dict[str, int] = defaultdict(int)
    node_failure_labels: dict[str, str] = {}
    edge_kind_counts = {"normal": 0, "condition": 0, "rollback": 0}
    events_with_runs: set[str] = set()
    first_run_success_events = 0
    workflow_completed_events: set[str] = set()
    acceptance_converted_events: set[str] = set()
    acceptance_wait_seconds: list[int] = []

    for record in records:
        _accumulate_specs(record, spec_versions_by_workflow)
        _accumulate_edges(record, edge_kind_counts)
        _accumulate_runs(record, run_acc, windows, high_resume_events, events_with_runs)
        first_ok = _first_run_success(record)
        if first_ok is True:
            first_run_success_events += 1
        _accumulate_steps(
            record,
            step_states,
            step_durations,
            step_duration_by_agent,
            windows,
        )
        _accumulate_audit(
            record,
            audit_acc,
            windows,
            node_failures,
            node_failure_labels,
            workflow_completed_events,
            acceptance_converted_events,
            acceptance_wait_seconds,
            label_resolver,
        )

    spec_version_total = sum(len(versions) for versions in spec_versions_by_workflow.values())
    run_stats = _build_run_stats(run_acc, high_resume_events)
    planning = _build_planning_stats(audit_acc, spec_version_total)
    node_stats = _build_node_stats(
        step_states,
        step_durations,
        step_duration_by_agent,
        node_failures,
        node_failure_labels,
        label_resolver,
    )
    quality = _build_quality_stats(
        edge_kind_counts,
        audit_acc,
        len(events_with_runs),
        first_run_success_events,
        workflow_completed_events,
        acceptance_converted_events,
        acceptance_wait_seconds,
    )
    return DashboardWorkflowExecutionSnapshot(
        runStats=run_stats,
        planningAndLifecycle=planning,
        nodeStats=node_stats,
        edgesAndQuality=quality,
        generatedAt=now_datetime(),
    )


def _calendar_windows(today: date) -> _CalendarWindows:
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    recent_7_start = today - timedelta(days=6)
    recent_30_start = today - timedelta(days=29)
    return _CalendarWindows(
        today=(today, today),
        this_week=(week_start, today),
        this_month=(month_start, today),
        recent_7=(recent_7_start, today),
        recent_30=(recent_30_start, today),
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


def _parse_record_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return _parse_datetime(value)


def _run_duration_seconds(run: WorkflowRunRecord) -> int | None:
    if run.status != "completed":
        return None
    started = _parse_record_datetime(run.started_at)
    ended = _parse_record_datetime(run.ended_at)
    if started is None or ended is None:
        return None
    return max(0, int((ended - started).total_seconds()))


def _step_duration_seconds(step: WorkflowStep) -> int | None:
    if step.state != "done" or not step.startedAt or not step.completedAt:
        return None
    started = _parse_record_datetime(step.startedAt)
    completed = _parse_record_datetime(step.completedAt)
    if started is None or completed is None:
        return None
    return max(0, int((completed - started).total_seconds()))


def _step_window_date(step: WorkflowStep) -> date | None:
    for value in (step.completedAt, step.startedAt):
        parsed = _parse_record_datetime(value)
        if parsed is not None:
            return parsed.date()
    return None


def _accumulate_specs(
    record: WorkflowDashboardRecord,
    spec_versions_by_workflow: dict[str, set[int]],
) -> None:
    for spec in record.workflow_specs:
        spec_versions_by_workflow[spec.workflow_id].add(spec.version)


def _accumulate_edges(
    record: WorkflowDashboardRecord,
    edge_kind_counts: dict[str, int],
) -> None:
    for edge in record.workflow_edges:
        kind = edge.kind if edge.kind in edge_kind_counts else "normal"
        edge_kind_counts[kind] = edge_kind_counts.get(kind, 0) + 1


def _accumulate_runs(
    record: WorkflowDashboardRecord,
    acc: _RunAccumulator,
    windows: _CalendarWindows,
    high_resume_events: set[str],
    events_with_runs: set[str],
) -> None:
    if not record.workflow_runs:
        return
    events_with_runs.add(record.event_id)
    max_resume = max(run.resume_count for run in record.workflow_runs)
    if max_resume >= HIGH_RESUME_THRESHOLD:
        high_resume_events.add(record.event_id)

    for run in record.workflow_runs:
        acc.total += 1
        status = run.status if run.status in acc.by_status else "pending"
        acc.by_status[status] = acc.by_status.get(status, 0) + 1
        acc.resume_counts.append(run.resume_count)
        duration = _run_duration_seconds(run)
        if duration is not None:
            acc.duration_seconds.append(duration)
        started = _parse_record_datetime(run.started_at)
        if started is not None:
            run_date = started.date()
            for key in _windows_for_date(run_date, windows):
                acc.window_totals[key] += 1
                if run.status == "completed":
                    acc.window_completed[key] += 1
                elif run.status == "failed":
                    acc.window_failed[key] += 1


def _first_run_success(record: WorkflowDashboardRecord) -> bool | None:
    runs = [run for run in record.workflow_runs if run.started_at]
    if not runs:
        return None
    runs.sort(key=lambda run: run.started_at or "")
    return runs[0].status == "completed"


def _accumulate_steps(
    record: WorkflowDashboardRecord,
    step_states: dict[str, int],
    step_durations: list[int],
    step_duration_by_agent: dict[str, list[int]],
    windows: _CalendarWindows,
) -> None:
    del windows  # step window metrics omitted in v1 totals; timestamps still feed duration lists
    for step in record.workflow:
        if step.state in step_states:
            step_states[step.state] += 1
        duration = _step_duration_seconds(step)
        if duration is not None:
            step_durations.append(duration)
            key = step.agentId or step.role or "unknown"
            step_duration_by_agent[key].append(duration)


def _audit_node_id(log: AuditLogRecord) -> str | None:
    node_id = log.payload.get("node_id")
    if node_id:
        return str(node_id)
    return None


def _audit_error_text(log: AuditLogRecord) -> str | None:
    error = log.payload.get("error")
    if error:
        return str(error)
    return None


def _is_node_failure_audit(log: AuditLogRecord) -> bool:
    node_id = _audit_node_id(log)
    if not node_id:
        return False
    if _audit_error_text(log):
        return True
    return log.action in NODE_FAILURE_ACTIONS


def _accumulate_audit(
    record: WorkflowDashboardRecord,
    acc: _AuditAccumulator,
    windows: _CalendarWindows,
    node_failures: dict[str, int],
    node_failure_labels: dict[str, str],
    workflow_completed_events: set[str],
    acceptance_converted_events: set[str],
    acceptance_wait_seconds: list[int],
    label_resolver: DashboardLabelResolver,
) -> None:
    completed_at: datetime | None = None
    accepted_at: datetime | None = None

    for log in record.audit_logs:
        acc.counts[log.action] = acc.counts.get(log.action, 0) + 1
        bucket = classify_protocol_audit(log)
        breakdown = acc.protocol_parse_breakdown
        if bucket == "manager_planning":
            if log.action == AUDIT_RISK_PROTOCOL_PARSE_FAILED:
                breakdown.planning_risk += 1
            elif log.action == AUDIT_PLANNING_BLOCKED_BY_RISK:
                breakdown.planning_risk += 1
        elif bucket == "manager_converter":
            if log.action == AUDIT_PROTOCOL_PARSE_FAILED:
                breakdown.converter += 1
            elif log.action == AUDIT_CONVERTER_TIMEOUT:
                breakdown.converter_timeout += 1
            elif log.action == AUDIT_CONVERTER_MANAGER_MISSING:
                breakdown.converter_manager_missing += 1
            elif log.action == AUDIT_CONVERTER_CONTEXT_TRUNCATED:
                breakdown.converter_context_truncated += 1
        parsed = _parse_record_datetime(log.at)
        if parsed is not None:
            for key in _windows_for_date(parsed.date(), windows):
                acc.window_counts[key][log.action] += 1

        if log.action == AUDIT_WORKFLOW_COMPLETED:
            workflow_completed_events.add(record.event_id)
            completed_at = _parse_record_datetime(log.at) or completed_at
        if log.action == AUDIT_EVENT_ACCEPTED:
            accepted_at = _parse_record_datetime(log.at) or accepted_at

        if _is_node_failure_audit(log):
            node_id = _audit_node_id(log)
            if node_id:
                node_failures[node_id] += 1
                node_failure_labels[node_id] = label_resolver.node_failure_label(
                    record, node_id
                )

    if record.lifecycle == EventLifecycle.COMPLETED:
        acceptance_converted_events.add(record.event_id)
    if AUDIT_EVENT_ACCEPTED in {log.action for log in record.audit_logs}:
        acceptance_converted_events.add(record.event_id)

    if completed_at and accepted_at and accepted_at >= completed_at:
        acceptance_wait_seconds.append(int((accepted_at - completed_at).total_seconds()))


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator, 4)


def _percentile(sorted_values: list[int], ratio: float) -> int | None:
    if not sorted_values:
        return None
    index = max(0, min(len(sorted_values) - 1, int(round((len(sorted_values) - 1) * ratio))))
    return sorted_values[index]


def _build_run_stats(
    acc: _RunAccumulator,
    high_resume_events: set[str],
) -> DashboardWorkflowRunStats:
    terminal = sum(acc.by_status[s] for s in TERMINAL_RUN_STATUSES)
    completed = acc.by_status["completed"]
    failed = acc.by_status["failed"]
    cancelled = acc.by_status["cancelled"]
    paused = acc.by_status["paused"]
    total = acc.total
    durations = sorted(acc.duration_seconds)
    resume_avg = (
        round(sum(acc.resume_counts) / len(acc.resume_counts), 2) if acc.resume_counts else None
    )
    time_window = {
        key: DashboardWorkflowRunWindowSummary(
            totalRuns=acc.window_totals[key],
            completedRuns=acc.window_completed[key],
            failedRuns=acc.window_failed[key],
        )
        for key in TIME_WINDOW_KEYS
    }
    return DashboardWorkflowRunStats(
        total=total,
        statusBreakdown=[
            DashboardWorkflowRunStatusItem(status=status, count=acc.by_status[status])
            for status in RUN_STATUSES
        ],
        successRate=_rate(completed, terminal),
        failureRate=_rate(failed, total),
        pausedRate=_rate(paused, total),
        cancelledRate=_rate(cancelled, total),
        duration=DashboardOverviewDurationStats(
            averageSeconds=round(sum(durations) / len(durations)) if durations else None,
            medianSeconds=round(median(durations)) if durations else None,
        ),
        durationPercentiles=DashboardWorkflowDurationPercentiles(
            p50Seconds=_percentile(durations, 0.5),
            p90Seconds=_percentile(durations, 0.9),
            p99Seconds=_percentile(durations, 0.99),
        ),
        averageResumeCount=resume_avg,
        highResumeEventCount=len(high_resume_events),
        timeWindow=time_window,
    )


def _audit_count(acc: _AuditAccumulator, action: str) -> int:
    return acc.counts.get(action, 0)


def _build_planning_stats(
    acc: _AuditAccumulator,
    spec_version_total: int,
) -> DashboardWorkflowPlanningStats:
    audit = DashboardWorkflowAuditCounts(
        draftCreated=_audit_count(acc, AUDIT_DRAFT_CREATED),
        draftFailed=_audit_count(acc, AUDIT_DRAFT_FAILED),
        planningBlockedByRisk=_audit_count(acc, AUDIT_PLANNING_BLOCKED),
        workflowCompleted=_audit_count(acc, AUDIT_WORKFLOW_COMPLETED),
        workflowFailed=_audit_count(acc, AUDIT_WORKFLOW_FAILED),
        workflowPaused=_audit_count(acc, AUDIT_WORKFLOW_PAUSED),
        executionCancelled=_audit_count(acc, AUDIT_EXECUTION_CANCELLED),
    )
    time_window = {
        key: DashboardWorkflowTimeWindowAuditCounts(
            draftCreated=acc.window_counts[key].get(AUDIT_DRAFT_CREATED, 0),
            draftFailed=acc.window_counts[key].get(AUDIT_DRAFT_FAILED, 0),
            planningBlockedByRisk=acc.window_counts[key].get(AUDIT_PLANNING_BLOCKED, 0),
            workflowCompleted=acc.window_counts[key].get(AUDIT_WORKFLOW_COMPLETED, 0),
            workflowFailed=acc.window_counts[key].get(AUDIT_WORKFLOW_FAILED, 0),
            workflowPaused=acc.window_counts[key].get(AUDIT_WORKFLOW_PAUSED, 0),
            executionCancelled=acc.window_counts[key].get(AUDIT_EXECUTION_CANCELLED, 0),
            routingDeprecatedFallback=acc.window_counts[key].get(AUDIT_ROUTING_FALLBACK, 0),
            protocolParseFailed=acc.window_counts[key].get(AUDIT_PROTOCOL_PARSE_FAILED, 0),
        )
        for key in TIME_WINDOW_KEYS
    }
    return DashboardWorkflowPlanningStats(
        specVersionCountTotal=spec_version_total,
        audit=audit,
        timeWindow=time_window,
    )


def _build_node_stats(
    step_states: dict[str, int],
    step_durations: list[int],
    step_duration_by_agent: dict[str, list[int]],
    node_failures: dict[str, int],
    node_failure_labels: dict[str, str],
    label_resolver: DashboardLabelResolver,
) -> DashboardWorkflowNodeStats:
    done = step_states["done"]
    active = step_states["active"]
    pending = step_states["pending"]
    skipped = step_states["skipped"]
    total_steps = done + active + pending + skipped
    completion_denominator = done + active + pending
    avg_step = (
        round(sum(step_durations) / len(step_durations)) if step_durations else None
    )
    slowest = sorted(
        (
            (agent_key, round(sum(values) / len(values)))
            for agent_key, values in step_duration_by_agent.items()
            if values
        ),
        key=lambda item: item[1],
        reverse=True,
    )[:TOP_BREAKDOWN_LIMIT]
    failures = sorted(node_failures.items(), key=lambda item: item[1], reverse=True)[
        :TOP_BREAKDOWN_LIMIT
    ]
    return DashboardWorkflowNodeStats(
        stateCounts=DashboardWorkflowNodeStateCounts(
            total=total_steps,
            done=done,
            active=active,
            pending=pending,
            skipped=skipped,
        ),
        completionRate=_rate(done, completion_denominator),
        skipRate=_rate(skipped, total_steps),
        averageStepDurationSeconds=avg_step,
        slowestNodes=[
            DashboardOverviewBreakdownItem(
                id=agent_id,
                label=label_resolver.agent_label(agent_id),
                count=avg_seconds,
            )
            for agent_id, avg_seconds in slowest
        ],
        topNodeFailures=[
            DashboardOverviewBreakdownItem(
                id=node_id,
                label=node_failure_labels.get(node_id, node_id),
                count=count,
            )
            for node_id, count in failures
        ],
    )


def _build_quality_stats(
    edge_kind_counts: dict[str, int],
    audit_acc: _AuditAccumulator,
    events_with_runs: int,
    first_run_success_events: int,
    workflow_completed_events: set[str],
    acceptance_converted_events: set[str],
    acceptance_wait_seconds: list[int],
) -> DashboardWorkflowQualityStats:
    total_edges = sum(edge_kind_counts.values())
    condition = edge_kind_counts.get("condition", 0)
    rollback = edge_kind_counts.get("rollback", 0)
    normal = edge_kind_counts.get("normal", 0)
    waits = sorted(acceptance_wait_seconds)
    breakdown = audit_acc.protocol_parse_breakdown
    return DashboardWorkflowQualityStats(
        edgeKindRates=DashboardWorkflowEdgeKindRates(
            conditionRate=_rate(condition, total_edges),
            rollbackRate=_rate(rollback, total_edges),
            normalRate=_rate(normal, total_edges),
            totalEdges=total_edges,
        ),
        routingDeprecatedFallbackCount=_audit_count(audit_acc, AUDIT_ROUTING_FALLBACK),
        protocolParseFailedCount=_audit_count(audit_acc, AUDIT_PROTOCOL_PARSE_FAILED),
        protocolParseBreakdown=DashboardProtocolParseBreakdown(
            planningRisk=breakdown.planning_risk,
            converter=breakdown.converter,
            converterTimeout=breakdown.converter_timeout,
            converterManagerMissing=breakdown.converter_manager_missing,
            converterContextTruncated=breakdown.converter_context_truncated,
        ),
        acceptance=DashboardWorkflowAcceptanceStats(
            firstRunSuccessRate=_rate(first_run_success_events, events_with_runs),
            acceptanceConversionRate=_rate(
                len(acceptance_converted_events),
                len(workflow_completed_events),
            ),
            acceptanceWaitDuration=DashboardOverviewDurationStats(
                averageSeconds=round(sum(waits) / len(waits)) if waits else None,
                medianSeconds=round(median(waits)) if waits else None,
            ),
        ),
    )
