from __future__ import annotations

from dataclasses import dataclass, field

from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import (
    AuditLogRecord,
    WorkflowRunRecord,
    WorkflowSpecRecord,
)
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import EventSummary, WorkflowEdgeView, WorkflowStep


@dataclass
class WorkflowDashboardRecord:
    """Lightweight event slice for dashboard workflow execution aggregation."""

    event_id: str
    lifecycle: EventLifecycle
    summary: EventSummary
    workflow: list[WorkflowStep] = field(default_factory=list)
    workflow_edges: list[WorkflowEdgeView] = field(default_factory=list)
    workflow_specs: list[WorkflowSpecRecord] = field(default_factory=list)
    workflow_runs: list[WorkflowRunRecord] = field(default_factory=list)
    audit_logs: list[AuditLogRecord] = field(default_factory=list)


def workflow_dashboard_record_from_event(record: EventRecord) -> WorkflowDashboardRecord:
    return WorkflowDashboardRecord(
        event_id=record.summary.id,
        lifecycle=record.lifecycle,
        summary=record.summary,
        workflow=list(record.workflow),
        workflow_edges=list(record.workflow_edges),
        workflow_specs=list(record.workflow_specs),
        workflow_runs=list(record.workflow_runs),
        audit_logs=list(record.audit_logs),
    )
