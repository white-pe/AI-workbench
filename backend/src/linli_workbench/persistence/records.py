from __future__ import annotations

from dataclasses import dataclass, field

from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.risk_monitoring import RiskAssessmentRecord, RiskMonitorMode
from linli_workbench.domain.workflow_spec import (
    AgentSessionRecord,
    AuditLogRecord,
    WorkflowRunRecord,
    WorkflowSpec,
    WorkflowSpecRecord,
)
from linli_workbench.schemas.workbench import (
    EventSummary,
    FileItem,
    Member,
    Message,
    WorkflowEdgeView,
    WorkflowStep,
)


@dataclass
class EventRecord:
    summary: EventSummary
    lifecycle: EventLifecycle
    members: list[Member]
    workflow: list[WorkflowStep]
    files: list[FileItem]
    messages: list[Message]
    workflow_edges: list[WorkflowEdgeView] = field(default_factory=list)
    staged_files: list[FileItem] = field(default_factory=list)
    workflow_spec: WorkflowSpec | None = None
    workflow_id: str | None = None
    workflow_specs: list[WorkflowSpecRecord] = field(default_factory=list)
    workflow_runs: list[WorkflowRunRecord] = field(default_factory=list)
    agent_sessions: dict[str, AgentSessionRecord] = field(default_factory=dict)
    audit_logs: list[AuditLogRecord] = field(default_factory=list)
    confirmed: bool = False
    planning_message_id: str | None = None
    manager_id: str | None = None
    candidate_agent_ids: list[str] = field(default_factory=list)
    risk_monitor_agent_id: str | None = None
    risk_monitor_mode: RiskMonitorMode = "strict"
    auto_proceed_enabled: bool = False
    risk_assessments: list[RiskAssessmentRecord] = field(default_factory=list)
    pending_human_actions: list[dict] = field(default_factory=list)
    execution_cancel_requested: bool = False
    guide_draft: bool = False
    planning_error: str | None = None
    created_by_user_id: int | None = None
    data_source_id: str | None = None
    participant_user_ids: list[int] = field(default_factory=list)
