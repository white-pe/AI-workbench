from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from linli_workbench.domain.risk_monitoring import RiskAssessmentRecord
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.persistence.risk_compliance_dashboard_record import RiskComplianceDashboardRecord
from linli_workbench.schemas.dashboard import (
    DashboardOverviewBreakdownItem,
    DashboardRiskComplianceAssessmentTotals,
    DashboardRiskComplianceAuditCounts,
    DashboardRiskComplianceFlowInterruption,
    DashboardRiskComplianceLifecycleCrossTab,
    DashboardRiskComplianceLifecycleCrossTabRow,
    DashboardRiskComplianceRepeatAssessment,
    DashboardRiskComplianceRepeatEventItem,
    DashboardRiskComplianceSnapshot,
    DashboardRiskComplianceTrend,
    DashboardRiskComplianceTrendPoint,
)
from linli_workbench.services.dashboard_agent_health import parse_dashboard_datetime
from linli_workbench.services.dashboard_display_labels import DashboardLabelResolver

AUDIT_RISK_PROTOCOL_PARSE_FAILED = "risk_monitor.protocol_parse_failed"
AUDIT_PLANNING_BLOCKED_BY_RISK = "workflow.planning_blocked_by_risk"

TOP_BREAKDOWN_LIMIT = 10

RISK_LEVELS = ("none", "low", "medium", "high", "critical")
LEVEL_RANK = {"none": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
LEVEL_LABELS = {
    "none": "无风险",
    "low": "低",
    "medium": "中",
    "high": "高",
    "critical": "严重",
}

STAGE_KEYS = (
    "task_submission",
    "planning_review",
    "pre_node_execution",
    "post_node_execution",
    "execution_retry",
    "workflow_exception",
    "final_review",
)
STAGE_LABELS = {
    "task_submission": "任务提交",
    "planning_review": "规划审查",
    "pre_node_execution": "节点执行前",
    "post_node_execution": "节点输出",
    "execution_retry": "流程重试",
    "workflow_exception": "流程异常",
    "final_review": "最终复核",
}

DISPLAY_LIFECYCLES = (
    "establishing",
    "awaiting_confirmation",
    "executing",
    "awaiting_acceptance",
    "completed",
)
LIFECYCLE_LABELS = {
    "establishing": "规划中",
    "awaiting_confirmation": "待执行",
    "executing": "执行中",
    "awaiting_acceptance": "待验收",
    "completed": "已完成",
}


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator, 4)


def _overview_lifecycle_value(lifecycle: str) -> str:
    if lifecycle == "draft":
        return "establishing"
    return lifecycle


def _max_level(assessments: list[RiskAssessmentRecord]) -> str:
    best = "none"
    best_rank = 0
    for assessment in assessments:
        level = assessment.overallRiskLevel
        rank = LEVEL_RANK.get(level, 0)
        if rank > best_rank:
            best_rank = rank
            best = level
    return best


def _flatten_assessments(records: list[RiskComplianceDashboardRecord]) -> list[tuple[str, RiskAssessmentRecord]]:
    rows: list[tuple[str, RiskAssessmentRecord]] = []
    for record in records:
        for assessment in record.risk_assessments:
            rows.append((record.event_id, assessment))
    return rows


def _build_level_breakdown(counter: Counter[str]) -> list[DashboardOverviewBreakdownItem]:
    return [
        DashboardOverviewBreakdownItem(
            id=level,
            label=LEVEL_LABELS[level],
            count=counter.get(level, 0),
        )
        for level in RISK_LEVELS
    ]


def _build_stage_breakdown(counter: Counter[str]) -> list[DashboardOverviewBreakdownItem]:
    return [
        DashboardOverviewBreakdownItem(
            id=stage,
            label=STAGE_LABELS.get(stage, stage),
            count=counter.get(stage, 0),
        )
        for stage in STAGE_KEYS
        if counter.get(stage, 0) > 0
    ] + [
        DashboardOverviewBreakdownItem(
            id=stage,
            label=stage,
            count=count,
        )
        for stage, count in sorted(counter.items())
        if stage not in STAGE_KEYS and count > 0
    ]


def _build_trend_points(
    assessments: list[tuple[str, RiskAssessmentRecord]],
    *,
    start: date,
    end: date,
) -> list[DashboardRiskComplianceTrendPoint]:
    daily_total: Counter[date] = Counter()
    daily_high: Counter[date] = Counter()
    for _, assessment in assessments:
        at_dt = parse_dashboard_datetime(assessment.createdAt)
        if at_dt is None:
            continue
        day = at_dt.date()
        if day < start or day > end:
            continue
        daily_total[day] += 1
        if assessment.overallRiskLevel in ("high", "critical"):
            daily_high[day] += 1

    points: list[DashboardRiskComplianceTrendPoint] = []
    day = start
    while day <= end:
        points.append(
            DashboardRiskComplianceTrendPoint(
                date=day.isoformat(),
                assessmentCount=daily_total.get(day, 0),
                highCriticalCount=daily_high.get(day, 0),
            )
        )
        day += timedelta(days=1)
    return points


def build_risk_compliance_snapshot(
    records: list[RiskComplianceDashboardRecord],
    *,
    scope_event_count: int,
    today: date | None = None,
) -> DashboardRiskComplianceSnapshot:
    today = today or datetime.now().date()
    recent_7_start = today - timedelta(days=6)
    recent_30_start = today - timedelta(days=29)

    flat = _flatten_assessments(records)
    assessments = [item[1] for item in flat]
    total = len(assessments)

    should_block_count = sum(1 for a in assessments if a.shouldBlock)
    level_counter: Counter[str] = Counter(a.overallRiskLevel for a in assessments)
    stage_counter: Counter[str] = Counter(a.stage for a in assessments)

    high_risk_events = {
        event_id
        for event_id, assessment in flat
        if assessment.overallRiskLevel in ("high", "critical")
    }

    findings_total = sum(len(a.findings or []) for a in assessments)
    attention_count = sum(1 for a in assessments if a.overallRiskLevel != "none")
    required_human_count = sum(1 for a in assessments if len(a.requiredHumanActions or []) > 0)

    final_reviews = [a for a in assessments if a.stage == "final_review"]
    final_review_total = len(final_reviews)
    final_review_pass = sum(1 for a in final_reviews if a.overallRiskLevel == "none")

    per_event_counts: Counter[str] = Counter()
    for record in records:
        if record.risk_assessments:
            per_event_counts[record.event_id] = len(record.risk_assessments)
    events_with_multiple = sum(1 for count in per_event_counts.values() if count > 1)
    top_events = sorted(per_event_counts.items(), key=lambda item: (-item[1], item[0]))[
        :TOP_BREAKDOWN_LIMIT
    ]
    title_by_event = {record.event_id: record.title for record in records}

    unresolved_risk_pending = 0
    historical_risk_pending = 0
    planning_blocked_audit = 0
    risk_protocol_failed = 0

    for record in records:
        for action in record.pending_human_actions:
            if action.get("source") != "risk_monitor":
                continue
            historical_risk_pending += 1
            if not action.get("resolved"):
                unresolved_risk_pending += 1
        for log in record.audit_logs:
            if log.action == AUDIT_PLANNING_BLOCKED_BY_RISK:
                planning_blocked_audit += 1
            elif log.action == AUDIT_RISK_PROTOCOL_PARSE_FAILED:
                risk_protocol_failed += 1

    cross_matrix: dict[tuple[str, str], int] = defaultdict(int)
    for record in records:
        lifecycle = _overview_lifecycle_value(record.lifecycle)
        if lifecycle not in DISPLAY_LIFECYCLES:
            continue
        max_level = _max_level(record.risk_assessments)
        cross_matrix[(max_level, lifecycle)] += 1

    lifecycle_columns = [
        DashboardOverviewBreakdownItem(
            id=lc,
            label=LIFECYCLE_LABELS[lc],
            count=sum(
                cross_matrix.get((level, lc), 0) for level in RISK_LEVELS
            ),
        )
        for lc in DISPLAY_LIFECYCLES
    ]
    cross_rows = [
        DashboardRiskComplianceLifecycleCrossTabRow(
            level=level,
            levelLabel=LEVEL_LABELS[level],
            countsByLifecycle={
                lc: cross_matrix.get((level, lc), 0) for lc in DISPLAY_LIFECYCLES
            },
        )
        for level in RISK_LEVELS
    ]

    agent_counter: Counter[str] = Counter()
    for assessment in assessments:
        agent_counter[assessment.monitorAgentId] += 1

    label_resolver = DashboardLabelResolver()
    monitor_breakdown = [
        DashboardOverviewBreakdownItem(
            id=agent_id,
            label=label_resolver.agent_label(agent_id),
            count=count,
        )
        for agent_id, count in agent_counter.most_common()
    ]

    return DashboardRiskComplianceSnapshot(
        scopeEventCount=scope_event_count,
        assessmentTotals=DashboardRiskComplianceAssessmentTotals(
            total=total,
            shouldBlockCount=should_block_count,
            blockRate=_rate(should_block_count, total),
            highRiskEventCount=len(high_risk_events),
            findingsTotal=findings_total,
            avgFindingsPerAssessment=round(findings_total / total, 2) if total > 0 else None,
            attentionCount=attention_count,
            requiredHumanActionsCount=required_human_count,
            finalReviewPassRate=_rate(final_review_pass, final_review_total),
            finalReviewTotal=final_review_total,
        ),
        levelBreakdown=_build_level_breakdown(level_counter),
        stageBreakdown=_build_stage_breakdown(stage_counter),
        riskTrend=DashboardRiskComplianceTrend(
            recent7Days=_build_trend_points(flat, start=recent_7_start, end=today),
            recent30Days=_build_trend_points(flat, start=recent_30_start, end=today),
        ),
        lifecycleCrossTab=DashboardRiskComplianceLifecycleCrossTab(
            lifecycleColumns=lifecycle_columns,
            rows=cross_rows,
        ),
        flowInterruption=DashboardRiskComplianceFlowInterruption(
            unresolvedRiskPending=unresolved_risk_pending,
            historicalRiskPending=historical_risk_pending,
            planningBlockedByRiskAudit=planning_blocked_audit,
        ),
        auditCounts=DashboardRiskComplianceAuditCounts(
            riskProtocolParseFailed=risk_protocol_failed,
            planningBlockedByRisk=planning_blocked_audit,
        ),
        monitorAgentBreakdown=monitor_breakdown,
        repeatAssessment=DashboardRiskComplianceRepeatAssessment(
            eventsWithMultiple=events_with_multiple,
            topEvents=[
                DashboardRiskComplianceRepeatEventItem(
                    eventId=event_id,
                    title=title_by_event.get(event_id, event_id),
                    count=count,
                )
                for event_id, count in top_events
                if count > 1
            ],
        ),
        generatedAt=now_datetime(),
    )
