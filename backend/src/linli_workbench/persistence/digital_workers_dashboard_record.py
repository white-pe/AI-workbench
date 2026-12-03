from __future__ import annotations

from dataclasses import dataclass, field

from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import AuditLogRecord, WorkflowRunRecord
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import EventSummary, Member, WorkflowStep


@dataclass
class AgentMessageSlice:
    id: str
    agent_id: str | None
    protocol_parse_status: str | None


@dataclass
class DigitalWorkersDashboardRecord:
    event_id: str
    lifecycle: EventLifecycle
    summary: EventSummary
    risk_monitor_agent_id: str | None = None
    workflow: list[WorkflowStep] = field(default_factory=list)
    workflow_runs: list[WorkflowRunRecord] = field(default_factory=list)
    audit_logs: list[AuditLogRecord] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    pending_human_actions: list[dict] = field(default_factory=list)
    agent_messages: list[AgentMessageSlice] = field(default_factory=list)


def digital_workers_dashboard_record_from_event(record: EventRecord) -> DigitalWorkersDashboardRecord:
    from linli_workbench.schemas.workbench import MessageAgent

    slices: list[AgentMessageSlice] = []
    for message in record.messages:
        if not isinstance(message, MessageAgent):
            continue
        slices.append(
            AgentMessageSlice(
                id=message.id,
                agent_id=message.agentId,
                protocol_parse_status=message.protocolParseStatus,
            )
        )
    return DigitalWorkersDashboardRecord(
        event_id=record.summary.id,
        lifecycle=record.lifecycle,
        summary=record.summary,
        risk_monitor_agent_id=record.risk_monitor_agent_id,
        workflow=list(record.workflow),
        workflow_runs=list(record.workflow_runs),
        audit_logs=list(record.audit_logs),
        members=list(record.members),
        pending_human_actions=list(record.pending_human_actions),
        agent_messages=slices,
    )
