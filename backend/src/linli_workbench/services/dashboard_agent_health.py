from __future__ import annotations

from datetime import datetime

from linli_workbench.persistence.records import EventRecord
from linli_workbench.persistence.workflow_dashboard_record import WorkflowDashboardRecord
from linli_workbench.schemas.agent import AgentCatalogItem
from linli_workbench.schemas.dashboard import AgentRunStatus
from linli_workbench.schemas.workbench import WorkflowStep

RESPONSE_BUCKET_MAX_SECONDS: tuple[int | None, ...] = (
    3 * 60,
    6 * 60,
    10 * 60,
    15 * 60,
    None,
)

EventScope = list[EventRecord] | list[WorkflowDashboardRecord]


def _event_workflow(record: EventRecord | WorkflowDashboardRecord) -> list[WorkflowStep]:
    return record.workflow


def parse_dashboard_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def step_duration_seconds(step: WorkflowStep) -> int | None:
    if not step.startedAt or not step.completedAt:
        return None
    started = parse_dashboard_datetime(step.startedAt)
    completed = parse_dashboard_datetime(step.completedAt)
    if started is None or completed is None:
        return None
    return max(0, int((completed - started).total_seconds()))


def average_completed_duration_seconds(steps: list[WorkflowStep]) -> int | None:
    durations = [d for d in (step_duration_seconds(step) for step in steps) if d is not None]
    if not durations:
        return None
    return round(sum(durations) / len(durations))


def bucket_max_seconds(seconds: int) -> int | None:
    for upper in RESPONSE_BUCKET_MAX_SECONDS:
        if upper is None or seconds <= upper:
            return upper
    return None


def response_time_bucket_counts(durations: list[int]) -> dict[int | None, int]:
    counts = {upper: 0 for upper in RESPONSE_BUCKET_MAX_SECONDS}
    for seconds in durations:
        counts[bucket_max_seconds(seconds)] += 1
    return counts


def steps_for_agent(
    agent: AgentCatalogItem,
    event_scope: EventScope,
) -> list[tuple[EventRecord | WorkflowDashboardRecord, WorkflowStep]]:
    result: list[tuple[EventRecord | WorkflowDashboardRecord, WorkflowStep]] = []
    for record in event_scope:
        for step in _event_workflow(record):
            if step.agentId == agent.id:
                result.append((record, step))
            elif not step.agentId and step.role == agent.name:
                result.append((record, step))
    return result


def agent_display_status(
    agent: AgentCatalogItem,
    event_scope: EventScope,
) -> AgentRunStatus:
    steps = steps_for_agent(agent, event_scope)
    if any(step.state == "active" for _, step in steps):
        return "running"
    return agent.status  # type: ignore[return-value]


def format_duration(seconds: int | None) -> str:
    if seconds is None:
        return "—"
    if seconds < 60:
        return f"{seconds}s"
    minutes = seconds / 60
    if minutes < 10:
        return f"{minutes:.1f}m"
    return f"{round(minutes)}m"
