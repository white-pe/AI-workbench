from __future__ import annotations

from typing import Any

from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.risk_monitoring import RiskAssessmentRecord
from linli_workbench.domain.workflow_spec import (
    AgentSessionRecord,
    AuditLogRecord,
    WorkflowRunRecord,
    WorkflowSpec,
    WorkflowSpecRecord,
)
from linli_workbench.persistence.records import EventRecord
from linli_workbench.persistence.summary_helpers import build_event_summary
from linli_workbench.domain.workflow_steps import normalize_workflow_steps
from linli_workbench.schemas.workbench import (
    EventSummary,
    FileItem,
    Member,
    Message,
    MessageAgent,
    MessagePlanning,
    MessageUserText,
    WorkflowEdgeView,
    WorkflowStep,
)


def parse_messages(raw: list[dict[str, Any]]) -> list[Message]:
    result: list[Message] = []
    for m in raw:
        kind = m.get("kind")
        if kind == "summary":
            continue
        if kind == "planning":
            result.append(MessagePlanning(**m))
        elif kind == "agent":
            result.append(MessageAgent(**m))
        else:
            result.append(MessageUserText(**m))
    return result


def messages_for_api(messages: list[Message]) -> list[Message]:
    return [m for m in messages if getattr(m, "kind", None) != "summary"]


def event_record_from_dict(item: dict[str, Any]) -> EventRecord:
    lifecycle = EventLifecycle(item["lifecycle"])
    summary_data = item["summary"]
    summary = build_event_summary(
        event_id=summary_data["id"],
        title=summary_data["title"],
        lifecycle=lifecycle,
        created_at=summary_data["createdAt"],
        updated_at=summary_data.get("updatedAt"),
        created_by_user_id=summary_data.get("createdByUserId"),
        has_pending_human_action=bool(summary_data.get("hasPendingHumanAction", False)),
        risk_monitor_mode=summary_data.get("riskMonitorMode") or item.get("riskMonitorMode") or "strict",
        auto_proceed_enabled=bool(
            summary_data.get("autoProceedEnabled", item.get("autoProceedEnabled", False))
        ),
    )
    record = EventRecord(
        summary=summary,
        lifecycle=lifecycle,
        members=[Member(**m) for m in item.get("members", [])],
        workflow=normalize_workflow_steps([WorkflowStep(**w) for w in item.get("workflow", [])]),
        workflow_edges=[WorkflowEdgeView(**e) for e in item.get("workflowEdges", [])],
        files=[FileItem(**f) for f in item.get("files", [])],
        staged_files=[FileItem(**f) for f in item.get("stagedFiles", [])],
        messages=parse_messages(item.get("messages", [])),
        confirmed=item.get("confirmed", False),
        planning_message_id=item.get("planningMessageId"),
        manager_id=item.get("managerId"),
        candidate_agent_ids=item.get("candidateAgentIds", []),
        risk_monitor_agent_id=item.get("riskMonitorAgentId"),
        risk_monitor_mode=item.get("riskMonitorMode") or "strict",
        auto_proceed_enabled=bool(item.get("autoProceedEnabled", False)),
        risk_assessments=[
            RiskAssessmentRecord.model_validate(assessment)
            for assessment in item.get("riskAssessments", [])
        ],
        pending_human_actions=item.get("pendingHumanActions", []),
        execution_cancel_requested=item.get("executionCancelRequested", False),
        guide_draft=item.get("guideDraft", False),
        planning_error=item.get("planningError"),
        created_by_user_id=item.get("createdByUserId"),
        data_source_id=item.get("dataSourceId"),
        participant_user_ids=[int(x) for x in item.get("participantUserIds", [])],
    )
    if item.get("workflowSpec"):
        record.workflow_spec = WorkflowSpec.model_validate(item["workflowSpec"])
    record.workflow_id = item.get("workflowId")
    record.workflow_specs = [
        WorkflowSpecRecord.model_validate(w) for w in item.get("workflowSpecs", [])
    ]
    record.workflow_runs = [
        WorkflowRunRecord.model_validate(r) for r in item.get("workflowRuns", [])
    ]
    record.agent_sessions = {
        agent_id: AgentSessionRecord.model_validate(session)
        for agent_id, session in item.get("agentSessions", {}).items()
    }
    record.audit_logs = [
        AuditLogRecord.model_validate(a) for a in item.get("auditLogs", [])
    ]
    return record


def event_record_to_dict(record: EventRecord) -> dict[str, Any]:
    data: dict[str, Any] = {
        "lifecycle": record.lifecycle.value,
        "confirmed": record.confirmed,
        "summary": record.summary.model_dump(),
        "members": [m.model_dump() for m in record.members],
        "workflow": [w.model_dump() for w in record.workflow],
        "workflowEdges": [e.model_dump(by_alias=True) for e in record.workflow_edges],
        "files": [f.model_dump() for f in record.files],
        "messages": [m.model_dump() for m in record.messages],
    }
    if record.staged_files:
        data["stagedFiles"] = [f.model_dump() for f in record.staged_files]
    if record.planning_message_id is not None:
        data["planningMessageId"] = record.planning_message_id
    if record.manager_id is not None:
        data["managerId"] = record.manager_id
    if record.candidate_agent_ids:
        data["candidateAgentIds"] = record.candidate_agent_ids
    if record.risk_monitor_agent_id is not None:
        data["riskMonitorAgentId"] = record.risk_monitor_agent_id
    if record.risk_monitor_mode != "strict":
        data["riskMonitorMode"] = record.risk_monitor_mode
    if record.auto_proceed_enabled:
        data["autoProceedEnabled"] = record.auto_proceed_enabled
    if record.risk_assessments:
        data["riskAssessments"] = [
            assessment.model_dump() for assessment in record.risk_assessments
        ]
    if record.pending_human_actions:
        data["pendingHumanActions"] = record.pending_human_actions
    if record.workflow_spec is not None:
        data["workflowSpec"] = record.workflow_spec.model_dump()
    if record.workflow_id is not None:
        data["workflowId"] = record.workflow_id
    if record.workflow_specs:
        data["workflowSpecs"] = [w.model_dump() for w in record.workflow_specs]
    if record.workflow_runs:
        data["workflowRuns"] = [r.model_dump() for r in record.workflow_runs]
    if record.agent_sessions:
        data["agentSessions"] = {
            agent_id: session.model_dump()
            for agent_id, session in record.agent_sessions.items()
        }
    if record.audit_logs:
        data["auditLogs"] = [a.model_dump() for a in record.audit_logs]
    if record.execution_cancel_requested:
        data["executionCancelRequested"] = record.execution_cancel_requested
    if record.guide_draft:
        data["guideDraft"] = record.guide_draft
    if record.planning_error:
        data["planningError"] = record.planning_error
    if record.created_by_user_id is not None:
        data["createdByUserId"] = record.created_by_user_id
    if record.data_source_id is not None:
        data["dataSourceId"] = record.data_source_id
    if record.participant_user_ids:
        data["participantUserIds"] = record.participant_user_ids
    return data
