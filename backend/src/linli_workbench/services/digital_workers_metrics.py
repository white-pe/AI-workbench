from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median

from linli_workbench.persistence.digital_workers_dashboard_record import (
    AgentMessageSlice,
    DigitalWorkersDashboardRecord,
)
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.schemas.agent import AgentCatalogItem
from linli_workbench.schemas.dashboard import (
    DashboardDigitalWorkersAgentRow,
    DashboardDigitalWorkersCatalogStats,
    DashboardDigitalWorkersCatalogStatus,
    DashboardDigitalWorkersExecutionSummary,
    DashboardDigitalWorkersMemberRoleStats,
    DashboardDigitalWorkersOfflineAlert,
    DashboardDigitalWorkersRiskCoverage,
    DashboardDigitalWorkersResponseTimeSection,
    DashboardDigitalWorkersRoleDuration,
    DashboardDigitalWorkersRuntimeStatus,
    DashboardDigitalWorkersSnapshot,
    DashboardDigitalWorkersStreamAnomalyStats,
    DashboardOverviewBreakdownItem,
    DashboardResponseTimeBucket,
)
from linli_workbench.services.dashboard_agent_health import (
    RESPONSE_BUCKET_MAX_SECONDS,
    agent_display_status,
    average_completed_duration_seconds,
    parse_dashboard_datetime,
    response_time_bucket_counts,
    step_duration_seconds,
    steps_for_agent,
)
from linli_workbench.domain.protocol_observability import (
    AUDIT_PROTOCOL_PARSE_FAILED,
    is_converter_stage_protocol_parse_failed,
)
from linli_workbench.services.dashboard_display_labels import DashboardLabelResolver
from linli_workbench.schemas.workbench import WorkflowStep
LOW_ACTIVITY_RECENT_DAYS = 7
TOP_BREAKDOWN_LIMIT = 10


def _bucket_models(counts: dict[int | None, int]) -> list[DashboardResponseTimeBucket]:
    return [
        DashboardResponseTimeBucket(maxSeconds=upper, count=counts[upper])
        for upper in RESPONSE_BUCKET_MAX_SECONDS
    ]


def _step_success_rate(steps: list[WorkflowStep]) -> tuple[float | None, int]:
    done = sum(1 for step in steps if step.state == "done")
    skipped = sum(1 for step in steps if step.state == "skipped")
    active = sum(1 for step in steps if step.state == "active")
    pending = sum(1 for step in steps if step.state == "pending")
    denominator = done + skipped + active
    if denominator == 0:
        return None, pending
    return done / denominator, pending


def _events_for_agent(agent: AgentCatalogItem, records: list[DigitalWorkersDashboardRecord]) -> set[str]:
    event_ids: set[str] = set()
    for record in records:
        for step in record.workflow:
            if step.agentId == agent.id or (not step.agentId and step.role == agent.name):
                event_ids.add(record.event_id)
    return event_ids


def _done_steps_since(
    agent: AgentCatalogItem,
    records: list[DigitalWorkersDashboardRecord],
    *,
    since: date,
) -> bool:
    for record in records:
        for step in record.workflow:
            if step.state != "done":
                continue
            if step.agentId != agent.id and (step.agentId or step.role != agent.name):
                continue
            completed = parse_dashboard_datetime(step.completedAt)
            if completed is not None and completed.date() >= since:
                return True
    return False


def build_digital_workers_snapshot(
    records: list[DigitalWorkersDashboardRecord],
    catalog_agents: list[AgentCatalogItem],
    *,
    today: date | None = None,
    low_activity_recent_days: int = LOW_ACTIVITY_RECENT_DAYS,
) -> DashboardDigitalWorkersSnapshot:
    today = today or datetime.now().date()
    low_activity_since = today - timedelta(days=low_activity_recent_days - 1)
    label_resolver = DashboardLabelResolver()

    catalog_online = sum(1 for agent in catalog_agents if agent.status == "online")
    catalog_offline = sum(1 for agent in catalog_agents if agent.status == "offline")

    running_agent_ids: set[str] = set()
    active_step_count = 0
    for record in records:
        for step in record.workflow:
            if step.state != "active":
                continue
            active_step_count += 1
            if step.agentId:
                running_agent_ids.add(step.agentId)

    manager_member_count = 0
    worker_member_count = 0
    for record in records:
        for member in record.members:
            role = (member.role or "").strip().lower()
            if role == "manager":
                manager_member_count += 1
            elif role == "agent":
                worker_member_count += 1

    scope_total = len(records)
    with_monitor = sum(1 for record in records if record.risk_monitor_agent_id)

    invalid_messages = 0
    protocol_audits = 0
    converter_stage_parse_failed = 0
    unresolved_protocol_pending = 0
    all_durations: list[int] = []
    durations_by_agent: dict[str, list[int]] = defaultdict(list)
    role_durations: dict[str, list[int]] = defaultdict(list)

    agent_rows: list[DashboardDigitalWorkersAgentRow] = []
    for agent in catalog_agents:
        pairs = steps_for_agent(agent, records)
        steps = [step for _, step in pairs]
        display = agent_display_status(agent, records)
        if display == "running":
            running_agent_ids.add(agent.id)

        rate, pending_count = _step_success_rate(steps)
        durations = [d for d in (step_duration_seconds(step) for step in steps) if d is not None]
        all_durations.extend(durations)
        durations_by_agent[agent.id].extend(durations)
        for step in steps:
            if step.state == "done":
                duration = step_duration_seconds(step)
                if duration is not None:
                    role_durations[step.role].append(duration)

        agent_messages = 0
        stream_anomaly_messages = 0
        for record in records:
            for message in record.agent_messages:
                if message.agent_id != agent.id:
                    continue
                agent_messages += 1
                if message.protocol_parse_status in ("invalid", "missing"):
                    stream_anomaly_messages += 1

        pending_human = 0
        for record in records:
            for action in record.pending_human_actions:
                if action.get("agentId") == agent.id and not action.get("resolved"):
                    pending_human += 1

        agent_rows.append(
            DashboardDigitalWorkersAgentRow(
                id=agent.id,
                label=label_resolver.agent_label(agent.id),
                role=agent.role,
                catalogStatus=agent.status,
                displayStatus=display,
                eventsParticipated=len(_events_for_agent(agent, records)),
                stepExecutions=len(steps),
                stepSuccessRate=rate,
                pendingStepCount=pending_count,
                averageDurationSeconds=average_completed_duration_seconds(steps),
                responseTimeBuckets=_bucket_models(response_time_bucket_counts(durations)),
                pendingHumanActions=pending_human,
                agentMessages=agent_messages,
                streamAnomalyMessages=stream_anomaly_messages,
            )
        )

    for record in records:
        for message in record.agent_messages:
            if message.protocol_parse_status in ("invalid", "missing"):
                invalid_messages += 1
        for log in record.audit_logs:
            if log.action == AUDIT_PROTOCOL_PARSE_FAILED:
                protocol_audits += 1
                if is_converter_stage_protocol_parse_failed(log):
                    converter_stage_parse_failed += 1
        for action in record.pending_human_actions:
            if (
                not action.get("resolved")
                and action.get("source") == "protocol_parse_failed"
            ):
                unresolved_protocol_pending += 1

    stream_anomaly_total = (
        invalid_messages + protocol_audits + unresolved_protocol_pending
    )

    busiest = sorted(
        agent_rows,
        key=lambda row: (
            sum(1 for r in records for s in r.workflow if s.state == "active" and s.agentId == row.id)
            + sum(1 for r in records for s in r.workflow if s.state == "done" and s.agentId == row.id)
        ),
        reverse=True,
    )[:TOP_BREAKDOWN_LIMIT]
    busiest_items = [
        DashboardOverviewBreakdownItem(
            id=row.id,
            label=row.label,
            count=row.stepExecutions,
        )
        for row in busiest
        if row.stepExecutions > 0
    ]

    low_activity: list[DashboardOverviewBreakdownItem] = []
    for agent in catalog_agents:
        if agent_display_status(agent, records) == "running":
            continue
        if _done_steps_since(agent, records, since=low_activity_since):
            continue
        low_activity.append(
            DashboardOverviewBreakdownItem(
                id=agent.id,
                label=label_resolver.agent_label(agent.id),
                count=0,
            )
        )
    low_activity = low_activity[:TOP_BREAKDOWN_LIMIT]

    offline_alerts: list[DashboardDigitalWorkersOfflineAlert] = []
    for agent in catalog_agents:
        if agent.status != "offline":
            continue
        active_for_agent = sum(
            1
            for record in records
            for step in record.workflow
            if step.state == "active" and step.agentId == agent.id
        )
        if active_for_agent > 0:
            offline_alerts.append(
                DashboardDigitalWorkersOfflineAlert(
                    agentId=agent.id,
                    label=label_resolver.agent_label(agent.id),
                    activeStepCount=active_for_agent,
                )
            )

    duration_by_role: list[DashboardDigitalWorkersRoleDuration] = []
    for role, durations in sorted(role_durations.items(), key=lambda item: item[0]):
        duration_by_role.append(
            DashboardDigitalWorkersRoleDuration(
                role=role,
                count=len(durations),
                averageSeconds=round(sum(durations) / len(durations)) if durations else None,
                medianSeconds=round(median(durations)) if durations else None,
            )
        )

    by_agent_buckets = {
        agent_id: _bucket_models(response_time_bucket_counts(durations))
        for agent_id, durations in durations_by_agent.items()
    }

    all_scoped_steps: list[WorkflowStep] = []
    for agent in catalog_agents:
        all_scoped_steps.extend(step for _, step in steps_for_agent(agent, records))
    aggregate_rate, aggregate_pending = _step_success_rate(all_scoped_steps)

    return DashboardDigitalWorkersSnapshot(
        catalog=DashboardDigitalWorkersCatalogStats(
            totalAgents=len(catalog_agents),
            catalogStatus=DashboardDigitalWorkersCatalogStatus(
                online=catalog_online,
                offline=catalog_offline,
            ),
            runtimeStatus=DashboardDigitalWorkersRuntimeStatus(
                running=len(running_agent_ids),
                activeStepCount=active_step_count,
            ),
        ),
        agents=agent_rows,
        busiestAgents=busiest_items,
        lowActivityAgents=low_activity,
        lowActivityRecentDays=low_activity_recent_days,
        memberRoles=DashboardDigitalWorkersMemberRoleStats(
            managers=manager_member_count,
            workers=worker_member_count,
        ),
        riskCoverage=DashboardDigitalWorkersRiskCoverage(
            withMonitor=with_monitor,
            total=scope_total,
            rate=(with_monitor / scope_total) if scope_total else 0.0,
        ),
        streamAnomalies=DashboardDigitalWorkersStreamAnomalyStats(
            invalidOrMissingMessages=invalid_messages,
            protocolParseFailedAudits=protocol_audits,
            converterStageParseFailed=converter_stage_parse_failed,
            unresolvedProtocolPending=unresolved_protocol_pending,
            streamAnomalyTotal=stream_anomaly_total,
        ),
        durationByRole=duration_by_role,
        offlineAlerts=offline_alerts,
        responseTime=DashboardDigitalWorkersResponseTimeSection(
            buckets=_bucket_models(response_time_bucket_counts(all_durations)),
            byAgent=by_agent_buckets,
        ),
        executionSummary=DashboardDigitalWorkersExecutionSummary(
            label="全部数字员工",
            stepSuccessRate=aggregate_rate,
            averageDurationSeconds=average_completed_duration_seconds(all_scoped_steps),
            pendingStepCount=aggregate_pending,
        ),
        generatedAt=now_datetime(),
    )
