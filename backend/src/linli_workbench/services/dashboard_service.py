from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median
from typing import Literal

from linli_workbench.core.config import get_settings
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.services.dashboard_display_labels import DashboardLabelResolver
from linli_workbench.services.dashboard_scope import list_dashboard_scope_summaries
from linli_workbench.services.human_in_loop_metrics import build_human_in_loop_snapshot
from linli_workbench.services.collaboration_files_metrics import (
    CollaborationNotificationSlice,
    build_collaboration_files_snapshot,
)
from linli_workbench.services.risk_compliance_metrics import build_risk_compliance_snapshot
from linli_workbench.services.workflow_execution_metrics import build_workflow_execution_snapshot
from linli_workbench.schemas.dashboard import DashboardWorkflowExecutionSnapshot
from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.persistence.memory_store import MemoryStore, get_store, now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.agent import AgentCatalogItem
from linli_workbench.schemas.dashboard import (
    AgentRunStatus,
    DashboardOverviewBreakdownItem,
    DashboardOverviewDurationStats,
    DashboardOverviewFolderStats,
    DashboardOverviewFunnelStep,
    DashboardOverviewLifecycleItem,
    DashboardOverviewSnapshot,
    DashboardOverviewTotals,
    DashboardOverviewTrendPoint,
    DashboardOverviewTrends,
    DashboardOverviewWindowSummary,
    DashboardWorkerRow,
    DashboardWorkerSection,
    DashboardResponseTimeBucket,
    DashboardResponseTimeSection,
    DashboardRiskItem,
    DashboardRiskSection,
    DashboardCollaborationFilesSnapshot,
    DashboardSnapshot,
    OverviewDisplayLifecycle,
    RiskLevel,
)
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.services.agent_catalog_service import AgentCatalogService
from linli_workbench.services.dashboard_agent_health import (
    RESPONSE_BUCKET_MAX_SECONDS,
    average_completed_duration_seconds,
    bucket_max_seconds,
    format_duration,
    parse_dashboard_datetime,
    steps_for_agent,
)
from linli_workbench.services.digital_workers_metrics import build_digital_workers_snapshot
from linli_workbench.schemas.dashboard import (
    DashboardDigitalWorkersSnapshot,
    DashboardHumanInLoopSnapshot,
    DashboardRiskComplianceSnapshot,
)
from linli_workbench.services.event_access import require_visible_async

DashboardStatusFilter = Literal["all", "running", "online", "offline"]
OVERVIEW_RAW_LIFECYCLES: tuple[str, ...] = (
    "establishing",
    "awaiting_confirmation",
    "executing",
    "awaiting_acceptance",
    "completed",
)
OVERVIEW_DISPLAY_LIFECYCLES: tuple[OverviewDisplayLifecycle, ...] = (
    "establishing",
    "awaiting_confirmation",
    "executing",
    "awaiting_acceptance",
    "completed",
)
IN_PROGRESS_LIFECYCLES = frozenset(
    {"establishing", "awaiting_confirmation", "executing", "awaiting_acceptance"}
)
LIFECYCLE_RANK: dict[str, int] = {
    "establishing": 0,
    "awaiting_confirmation": 1,
    "executing": 2,
    "awaiting_acceptance": 3,
    "completed": 4,
}
FUNNEL_STAGES: tuple[tuple[OverviewDisplayLifecycle, int], ...] = (
    ("establishing", 0),
    ("awaiting_confirmation", 1),
    ("executing", 2),
    ("awaiting_acceptance", 3),
    ("completed", 4),
)
TOP_BREAKDOWN_LIMIT = 10


class DashboardService:
    def __init__(
        self,
        store: MemoryStore | None = None,
        agent_service: AgentCatalogService | None = None,
    ) -> None:
        self.store = store or get_store()
        self.agent_service = agent_service or AgentCatalogService()

    def get_snapshot(
        self,
        status: DashboardStatusFilter = "all",
        limit_workers: int = 7,
        limit_risks: int = 4,
        event_id: str | None = None,
    ) -> DashboardSnapshot:
        if event_id is not None:
            record = run_async(require_visible_async(event_id, store=self.store))
            event_scope = [record]
            agents = self._agents_for_event(record)
        else:
            event_scope = list(self.store.iter_records())
            agents = self._visible_agents_for_current_user()

        rows = [self._worker_row(agent, event_scope) for agent in agents]
        filtered_rows = rows if status == "all" else [row for row in rows if row.status == status]
        risks = self._risk_items(agents, event_scope)
        return DashboardSnapshot(
            workers=DashboardWorkerSection(total=len(rows), rows=filtered_rows[:limit_workers]),
            risks=DashboardRiskSection(total=len(risks), items=risks[:limit_risks]),
            responseTime=DashboardResponseTimeSection(
                buckets=self._response_time_buckets(filtered_rows),
                filters=["全部", "运行中", "在线", "离线"],
            ),
            generatedAt=now_datetime(),
        )

    def get_event_overview_snapshot(self) -> DashboardOverviewSnapshot:
        records = self._overview_scope_records()
        label_resolver = DashboardLabelResolver.for_event_records(records)
        raw_counts = self._raw_lifecycle_counts(records)
        display_counts = self._display_lifecycle_counts(raw_counts)
        today = datetime.now().date()
        trends_7 = self._daily_trends(records, days=7, today=today)
        trends_30 = self._daily_trends(records, days=30, today=today)
        calendar = self._calendar_window_summaries(records, today=today)
        totals = DashboardOverviewTotals(
            total=len(records),
            inProgress=sum(raw_counts[key] for key in IN_PROGRESS_LIFECYCLES),
            completedTotal=raw_counts["completed"],
            awaitingAcceptance=raw_counts["awaiting_acceptance"],
            executing=raw_counts["executing"],
            awaitingConfirmation=raw_counts["awaiting_confirmation"],
            sessionUnplannedCount=raw_counts["establishing"],
            hasPendingHumanAction=sum(
                1
                for record in records
                if any(not action.get("resolved") for action in record.pending_human_actions)
            ),
            cancelRequested=sum(1 for record in records if record.execution_cancel_requested),
            hasParticipantsCount=sum(1 for record in records if record.participant_user_ids),
            boundDataSourceCount=sum(1 for record in records if record.data_source_id),
        )
        return DashboardOverviewSnapshot(
            totals=totals,
            lifecycleBreakdown=[
                DashboardOverviewLifecycleItem(lifecycle=lifecycle, count=display_counts[lifecycle])
                for lifecycle in OVERVIEW_DISPLAY_LIFECYCLES
            ],
            timeWindow={
                "today": calendar["today"],
                "thisWeek": calendar["thisWeek"],
                "thisMonth": calendar["thisMonth"],
                "recent7Days": DashboardOverviewWindowSummary(
                    created=sum(point.dailyCreated for point in trends_7),
                    completed=sum(point.dailyCompleted for point in trends_7),
                ),
                "recent30Days": DashboardOverviewWindowSummary(
                    created=sum(point.dailyCreated for point in trends_30),
                    completed=sum(point.dailyCompleted for point in trends_30),
                ),
            },
            trends=DashboardOverviewTrends(recent7Days=trends_7, recent30Days=trends_30),
            duration=self._completed_duration_stats(records),
            funnel=self._lifecycle_funnel(records),
            topCreators=self._top_creators(records, label_resolver),
            dataSourceBreakdown=self._data_source_breakdown(records),
            managerBreakdown=self._manager_breakdown(records, label_resolver),
            folderOrganization=self._folder_organization_stats(records),
            generatedAt=now_datetime(),
        )

    def get_workflow_execution_snapshot(self) -> DashboardWorkflowExecutionSnapshot:
        event_ids = [summary.id for summary in list_dashboard_scope_summaries(self.store)]
        records = self.store.load_workflow_dashboard_records(event_ids)
        return build_workflow_execution_snapshot(records)

    def get_digital_workers_snapshot(self) -> DashboardDigitalWorkersSnapshot:
        event_ids = [summary.id for summary in list_dashboard_scope_summaries(self.store)]
        records = self.store.load_digital_workers_dashboard_records(event_ids)
        return build_digital_workers_snapshot(
            records,
            self._visible_agents_for_current_user(),
        )

    def get_human_in_loop_snapshot(self) -> DashboardHumanInLoopSnapshot:
        summaries = list_dashboard_scope_summaries(self.store)
        event_ids = [summary.id for summary in summaries]
        records = self.store.load_human_in_loop_dashboard_records(event_ids)
        return build_human_in_loop_snapshot(records, scope_event_count=len(event_ids))

    def get_risk_compliance_snapshot(self) -> DashboardRiskComplianceSnapshot:
        summaries = list_dashboard_scope_summaries(self.store)
        event_ids = [summary.id for summary in summaries]
        records = self.store.load_risk_compliance_dashboard_records(event_ids)
        return build_risk_compliance_snapshot(records, scope_event_count=len(event_ids))

    def get_collaboration_files_snapshot(self) -> DashboardCollaborationFilesSnapshot:
        summaries = list_dashboard_scope_summaries(self.store)
        event_ids = [summary.id for summary in summaries]
        records = self.store.load_collaboration_files_dashboard_records(event_ids)
        notifications = self._collaboration_dashboard_notifications(event_ids)
        return build_collaboration_files_snapshot(
            records,
            scope_event_count=len(event_ids),
            notifications=notifications,
        )

    @staticmethod
    def _collaboration_dashboard_notifications(
        event_ids: list[str],
    ) -> list[CollaborationNotificationSlice]:
        if not event_ids:
            return []
        user_id = get_current_user_id()
        if user_id is None:
            return []
        return run_async(
            _fetch_collaboration_notifications_async(user_id, event_ids)
        )

    def _overview_scope_records(self) -> list[EventRecord]:
        records: list[EventRecord] = []
        for summary in list_dashboard_scope_summaries(self.store):
            record = self.store.require(summary.id)
            if record.guide_draft:
                continue
            records.append(record)
        return records

    @staticmethod
    def _overview_lifecycle_value(lifecycle: str) -> str:
        """Overview stats treat raw ``draft`` as ``establishing``."""
        if lifecycle == "draft":
            return "establishing"
        return lifecycle

    @staticmethod
    def _raw_lifecycle_counts(records: list[EventRecord]) -> dict[str, int]:
        counts = {name: 0 for name in OVERVIEW_RAW_LIFECYCLES}
        for record in records:
            lifecycle = DashboardService._overview_lifecycle_value(record.lifecycle.value)
            if lifecycle in counts:
                counts[lifecycle] += 1
        return counts

    @staticmethod
    def _display_lifecycle_counts(raw_counts: dict[str, int]) -> dict[OverviewDisplayLifecycle, int]:
        return {
            "establishing": raw_counts["establishing"],
            "awaiting_confirmation": raw_counts["awaiting_confirmation"],
            "executing": raw_counts["executing"],
            "awaiting_acceptance": raw_counts["awaiting_acceptance"],
            "completed": raw_counts["completed"],
        }

    @staticmethod
    def _lifecycle_rank(record: EventRecord) -> int:
        lifecycle = DashboardService._overview_lifecycle_value(record.lifecycle.value)
        return LIFECYCLE_RANK.get(lifecycle, -1)

    def _lifecycle_funnel(self, records: list[EventRecord]) -> list[DashboardOverviewFunnelStep]:
        return [
            DashboardOverviewFunnelStep(
                stage=stage,
                count=sum(1 for record in records if self._lifecycle_rank(record) >= min_rank),
            )
            for stage, min_rank in FUNNEL_STAGES
        ]

    def _completed_duration_stats(self, records: list[EventRecord]) -> DashboardOverviewDurationStats:
        durations: list[int] = []
        for record in records:
            if record.lifecycle != EventLifecycle.COMPLETED:
                continue
            started = self._summary_datetime(record.summary.createdAt)
            ended = self._summary_datetime(record.summary.updatedAt)
            if started is None or ended is None:
                continue
            durations.append(max(0, int((ended - started).total_seconds())))
        if not durations:
            return DashboardOverviewDurationStats()
        durations.sort()
        return DashboardOverviewDurationStats(
            averageSeconds=round(sum(durations) / len(durations)),
            medianSeconds=round(median(durations)),
        )

    @staticmethod
    def _top_creators(
        records: list[EventRecord],
        label_resolver: DashboardLabelResolver,
    ) -> list[DashboardOverviewBreakdownItem]:
        grouped: dict[str, int] = defaultdict(int)
        for record in records:
            creator = record.created_by_user_id or record.summary.created_by_user_id
            if creator is None:
                key = "unknown"
            else:
                key = str(creator)
            grouped[key] += 1
        ranked = sorted(grouped.items(), key=lambda item: (-item[1], item[0]))
        return [
            DashboardOverviewBreakdownItem(
                id=user_id,
                label=label_resolver.user_label(user_id),
                count=count,
            )
            for user_id, count in ranked[:TOP_BREAKDOWN_LIMIT]
        ]

    def _data_source_breakdown(self, records: list[EventRecord]) -> list[DashboardOverviewBreakdownItem]:
        labels = self._data_source_labels()
        grouped: dict[str, int] = defaultdict(int)
        for record in records:
            source_id = record.data_source_id or record.summary.data_source_id
            key = source_id or "unbound"
            grouped[key] += 1
        ranked = sorted(grouped.items(), key=lambda item: (-item[1], item[0]))
        return [
            DashboardOverviewBreakdownItem(
                id=source_id,
                label=labels.get(source_id, "未绑定数据源" if source_id == "unbound" else source_id),
                count=count,
            )
            for source_id, count in ranked[:TOP_BREAKDOWN_LIMIT]
        ]

    @staticmethod
    def _manager_breakdown(
        records: list[EventRecord],
        label_resolver: DashboardLabelResolver,
    ) -> list[DashboardOverviewBreakdownItem]:
        grouped: dict[str, int] = defaultdict(int)
        for record in records:
            manager_id = record.manager_id or "unassigned"
            grouped[manager_id] += 1
        ranked = sorted(grouped.items(), key=lambda item: (-item[1], item[0]))
        return [
            DashboardOverviewBreakdownItem(
                id=manager_id,
                label=label_resolver.manager_label(manager_id),
                count=count,
            )
            for manager_id, count in ranked[:TOP_BREAKDOWN_LIMIT]
        ]

    def _folder_organization_stats(self, records: list[EventRecord]) -> DashboardOverviewFolderStats:
        total = len(records)
        if total == 0:
            return DashboardOverviewFolderStats(folderedCount=0, totalCount=0, rate=0.0)
        user_id = get_current_user_id()
        if user_id is None:
            return DashboardOverviewFolderStats(folderedCount=0, totalCount=total, rate=0.0)
        from linli_workbench.services.event_folder_service import EventFolderService

        event_ids = [record.summary.id for record in records]
        folder_map = run_async(EventFolderService().folder_ids_for_events(user_id, event_ids))
        foldered = sum(1 for event_id in event_ids if folder_map.get(event_id))
        return DashboardOverviewFolderStats(
            folderedCount=foldered,
            totalCount=total,
            rate=round(foldered / total, 4),
        )

    def _data_source_labels(self) -> dict[str, str]:
        user_id = get_current_user_id()
        if user_id is None:
            return {}
        try:
            from linli_workbench.services.business_data.registry import DataSourceRegistry

            summaries = run_async(DataSourceRegistry().list_visible(user_id))
        except Exception:
            return {}
        return {item.id: item.name for item in summaries}

    def _calendar_window_summaries(
        self, records: list[EventRecord], *, today: date
    ) -> dict[str, DashboardOverviewWindowSummary]:
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)
        return {
            "today": self._window_summary(records, start=today, end=today),
            "thisWeek": self._window_summary(records, start=week_start, end=today),
            "thisMonth": self._window_summary(records, start=month_start, end=today),
        }

    def _window_summary(
        self, records: list[EventRecord], *, start: date, end: date
    ) -> DashboardOverviewWindowSummary:
        created = 0
        completed = 0
        for record in records:
            created_date = self._summary_date(record.summary.createdAt)
            if created_date is not None and start <= created_date <= end:
                created += 1
            if record.lifecycle.value != "completed":
                continue
            completed_date = self._summary_date(record.summary.updatedAt)
            if completed_date is not None and start <= completed_date <= end:
                completed += 1
        return DashboardOverviewWindowSummary(created=created, completed=completed)

    def _daily_trends(
        self, records: list[EventRecord], *, days: int, today: date
    ) -> list[DashboardOverviewTrendPoint]:
        day_offsets = [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
        created_counts = {day: 0 for day in day_offsets}
        completed_counts = {day: 0 for day in day_offsets}
        for record in records:
            created_date = self._summary_date(record.summary.createdAt)
            if created_date in created_counts:
                created_counts[created_date] += 1
            if record.lifecycle.value != "completed":
                continue
            completed_date = self._summary_date(record.summary.updatedAt)
            if completed_date in completed_counts:
                completed_counts[completed_date] += 1
        return [
            DashboardOverviewTrendPoint(
                date=day.isoformat(),
                dailyCreated=created_counts[day],
                dailyCompleted=completed_counts[day],
            )
            for day in day_offsets
        ]

    @staticmethod
    def _summary_date(value: str | None) -> date | None:
        parsed = DashboardService._summary_datetime(value)
        return parsed.date() if parsed is not None else None

    @staticmethod
    def _summary_datetime(value: str | None) -> datetime | None:
        if not value:
            return None
        parsed = _parse_datetime(value)
        if parsed is not None:
            return parsed
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    def _visible_agents_for_current_user(self) -> list[AgentCatalogItem]:
        user_id = get_current_user_id()
        if user_id is None:
            return self.agent_service.list_agents()
        return self.agent_service.list_agents_for_user(user_id)

    def _agents_for_event(self, record: EventRecord) -> list[AgentCatalogItem]:
        visible_ids = {agent.id for agent in self._visible_agents_for_current_user()}
        all_agents = self.agent_service.list_agents()
        by_id = {agent.id: agent for agent in all_agents}
        by_name = {agent.name: agent for agent in all_agents}
        ids: set[str] = set(record.candidate_agent_ids)
        if record.risk_monitor_agent_id:
            ids.add(record.risk_monitor_agent_id)
        for step in record.workflow:
            if step.agentId:
                ids.add(step.agentId)
            elif step.role in by_name:
                ids.add(by_name[step.role].id)
        return [by_id[agent_id] for agent_id in ids if agent_id in by_id and agent_id in visible_ids]

    def _worker_row(self, agent: AgentCatalogItem, event_scope: list[EventRecord]) -> DashboardWorkerRow:
        steps = steps_for_agent(agent, event_scope)
        active = next((item for item in steps if item[1].state == "active"), None)
        status: AgentRunStatus = "running" if active else agent.status  # type: ignore[assignment]
        status_label = "运行中" if active else agent.statusLabel
        duration_seconds = average_completed_duration_seconds([step for _, step in steps])
        return DashboardWorkerRow(
            id=agent.id,
            name=agent.name,
            role=agent.role,
            status=status,
            statusLabel=status_label,
            currentTask=self._current_task(active),
            progress=self._progress(active[0]) if active else None,
            responseTime=format_duration(duration_seconds),
            durationSeconds=duration_seconds,
        )

    @staticmethod
    def _current_task(active: tuple[EventRecord, WorkflowStep] | None) -> str:
        if active is None:
            return "—"
        record, step = active
        return f"{record.summary.title}-{step.title}"

    @staticmethod
    def _progress(record: EventRecord) -> int:
        total = len(record.workflow)
        if total == 0:
            return 0
        done = sum(1 for step in record.workflow if step.state == "done")
        return min(100, round(done / total * 100))

    def _risk_items(
        self,
        agents: list[AgentCatalogItem],
        event_scope: list[EventRecord],
    ) -> list[DashboardRiskItem]:
        risks: list[tuple[str, DashboardRiskItem]] = []
        risks.extend(self._monitor_assessment_risks(event_scope))
        risks.extend(self._human_action_risks(event_scope))
        risks.extend(self._run_risks(event_scope))
        risks.extend(self._offline_agent_risks(agents))
        risks.sort(key=lambda item: item[0], reverse=True)
        return [risk for _, risk in risks]

    def _monitor_assessment_risks(
        self, event_scope: list[EventRecord]
    ) -> list[tuple[str, DashboardRiskItem]]:
        risks: list[tuple[str, DashboardRiskItem]] = []
        stage_labels = {
            "task_submission": "任务提交",
            "planning_review": "规划审查",
            "pre_node_execution": "节点执行前",
            "post_node_execution": "节点输出",
            "execution_retry": "流程重试",
            "workflow_exception": "流程异常",
            "final_review": "最终复核",
        }
        for record in event_scope:
            for assessment in record.risk_assessments:
                if assessment.overallRiskLevel == "none":
                    continue
                level: RiskLevel = (
                    "high"
                    if assessment.overallRiskLevel in ("high", "critical")
                    else assessment.overallRiskLevel
                )
                subtitle = f"{stage_labels.get(assessment.stage, assessment.stage)} · {record.summary.title}"
                risks.append(
                    (
                        assessment.createdAt,
                        DashboardRiskItem(
                            id=assessment.id,
                            title=assessment.summary,
                            subtitle=subtitle,
                            level=level,
                            levelLabel=self._level_label(level),
                            time=assessment.createdAt,
                        ),
                    )
                )
        return risks

    def _human_action_risks(self, event_scope: list[EventRecord]) -> list[tuple[str, DashboardRiskItem]]:
        grouped: dict[str, list[tuple[EventRecord, dict]]] = defaultdict(list)
        for record in event_scope:
            for action in record.pending_human_actions:
                if action.get("resolved"):
                    continue
                title = action.get("actionLabel") or "待用户处理"
                grouped[str(title)].append((record, action))

        risks: list[tuple[str, DashboardRiskItem]] = []
        for index, (title, items) in enumerate(grouped.items(), start=1):
            records = {record.summary.id: record for record, _ in items}
            latest = max((self._risk_time(record, action) for record, action in items), default="")
            risks.append(
                (
                    latest,
                    DashboardRiskItem(
                        id=f"risk-human-{index}",
                        title=title,
                        subtitle=f"涉及 {len(records)} 个任务",
                        level="medium",
                        levelLabel="中风险",
                        time=latest or "—",
                    ),
                )
            )
        return risks

    def _run_risks(self, event_scope: list[EventRecord]) -> list[tuple[str, DashboardRiskItem]]:
        grouped: dict[tuple[RiskLevel, str], set[str]] = defaultdict(set)
        latest_by_key: dict[tuple[RiskLevel, str], str] = {}
        for record in event_scope:
            for run in record.workflow_runs:
                if run.status not in ("failed", "paused"):
                    continue
                key: tuple[RiskLevel, str] = (
                    "high" if run.status == "failed" else "medium",
                    "流程执行失败" if run.status == "failed" else "流程等待人工处理",
                )
                grouped[key].add(record.summary.id)
                latest_by_key[key] = max(latest_by_key.get(key, ""), run.ended_at or run.started_at or record.summary.createdAt)

        risks: list[tuple[str, DashboardRiskItem]] = []
        for index, ((level, title), event_ids) in enumerate(grouped.items(), start=1):
            latest = latest_by_key[(level, title)]
            risks.append(
                (
                    latest,
                    DashboardRiskItem(
                        id=f"risk-run-{index}",
                        title=title,
                        subtitle=f"涉及 {len(event_ids)} 个任务",
                        level=level,
                        levelLabel=self._level_label(level),
                        time=latest,
                    ),
                )
            )
        return risks

    @staticmethod
    def _offline_agent_risks(agents: list[AgentCatalogItem]) -> list[tuple[str, DashboardRiskItem]]:
        offline = [agent for agent in agents if agent.status == "offline"]
        if not offline:
            return []
        return [
            (
                "",
                DashboardRiskItem(
                    id="risk-agent-offline",
                    title="数字员工离线",
                    subtitle=f"涉及 {len(offline)} 个数字员工",
                    level="low",
                    levelLabel="低风险",
                    time="—",
                ),
            )
        ]

    @staticmethod
    def _risk_time(record: EventRecord, action: dict) -> str:
        raw = action.get("at") or action.get("createdAt") or record.summary.createdAt
        return str(raw)

    @staticmethod
    def _level_label(level: RiskLevel) -> str:
        return {"high": "高风险", "medium": "中风险", "low": "低风险"}[level]

    def _response_time_buckets(self, rows: list[DashboardWorkerRow]) -> list[DashboardResponseTimeBucket]:
        from linli_workbench.services.dashboard_agent_health import response_time_bucket_counts

        durations = [row.durationSeconds for row in rows if row.durationSeconds is not None]
        counts = response_time_bucket_counts(durations)
        return [
            DashboardResponseTimeBucket(maxSeconds=upper, count=counts[upper])
            for upper in RESPONSE_BUCKET_MAX_SECONDS
        ]


def _parse_datetime(value: str) -> datetime | None:
    return parse_dashboard_datetime(value)


async def _fetch_collaboration_notifications_async(
    user_id: int,
    event_ids: list[str],
) -> list[CollaborationNotificationSlice]:
    from sqlalchemy import select

    from linli_workbench.persistence.db import models as m
    from linli_workbench.persistence.db.engine import get_async_session_factory

    factory = get_async_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(m.NotificationRow).where(
                m.NotificationRow.user_id == user_id,
                m.NotificationRow.event_id.in_(event_ids),
            )
        )
        rows = list(result.scalars().all())
    return [
        CollaborationNotificationSlice(
            kind=row.kind,
            email_status=row.email_status,
            read=row.read_at is not None,
        )
        for row in rows
    ]
