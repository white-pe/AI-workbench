from __future__ import annotations

from typing import Any

from linli_workbench.domain.risk_monitoring import RiskAssessmentRecord
from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import (
    AgentSessionRecord,
    AuditLogRecord,
    WorkflowRunRecord,
    WorkflowSpec,
    WorkflowSpecRecord,
)
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.datetime_codec import api_str_to_dt_required, dt_to_api_str
from linli_workbench.persistence.db.payload_columns import (
    audit_log_to_row_fields,
    audit_row_to_payload,
    merge_message_row_dict,
    message_at_to_dt,
    pending_action_to_row_fields,
    pending_row_to_action,
    slim_message_payload,
)
from linli_workbench.persistence.event_serialization import parse_messages
from linli_workbench.persistence.records import EventRecord
from linli_workbench.persistence.digital_workers_dashboard_record import (
    AgentMessageSlice,
    DigitalWorkersDashboardRecord,
)
from linli_workbench.persistence.human_in_loop_dashboard_record import (
    HumanInLoopDashboardRecord,
    MentionMessageSlice,
)
from linli_workbench.persistence.collaboration_files_dashboard_record import (
    CollaborationFilesDashboardRecord,
    FileDashboardSlice,
    MessageDashboardSlice,
)
from linli_workbench.persistence.risk_compliance_dashboard_record import RiskComplianceDashboardRecord
from linli_workbench.persistence.workflow_dashboard_record import WorkflowDashboardRecord
from linli_workbench.persistence.summary_helpers import build_event_summary, legacy_summary_from_dict
from linli_workbench.domain.workflow_steps import normalize_workflow_steps
from linli_workbench.schemas.workbench import FileItem, Member, Message, WorkflowEdgeView, WorkflowStep


def _member_row_to_member(row: m.EventMemberRow) -> Member:
    return Member(
        id=f"m-{row.catalog_id}" if row.member_role == "agent" else f"m-{row.catalog_id}",
        name=row.display_name,
        role="Manager" if row.member_role == "manager" else "Agent",
        tag=row.tag,
        online=row.online,
    )


def _file_row_to_item(row: m.EventFileRow | m.EventStagedFileRow) -> FileItem:
    return FileItem(
        id=row.file_id,
        name=row.name,
        who=row.who,
        when=row.when,
        size=row.size,
        ext=row.ext,  # type: ignore[arg-type]
        mimeType=row.mime_type,
        byteSize=row.byte_size,
        objectKey=row.object_key,
        artifactRef=row.artifact_ref,
        source=row.source,  # type: ignore[arg-type]
        description=row.description,
        signedDownloadUrl=row.signed_download_url,
        signedUrlExpiresAt=row.signed_url_expires_at,
        ossSyncState=row.oss_sync_state,  # type: ignore[arg-type]
    )


def _workflow_step_row_to_step(row: m.EventWorkflowStepRow) -> WorkflowStep:
    return WorkflowStep(
        id=row.step_id,
        time=row.time,
        title=row.title,
        desc=row.description,
        role=row.role,
        state=row.state,  # type: ignore[arg-type]
        nodeId=row.node_id,
        agentId=row.agent_id,
        statusLabel=row.status_label,
        startedAt=row.started_at,
        completedAt=row.completed_at,
        latestOutput=row.latest_output,
        messageId=row.message_id,
    )


def _planning_message_id_from_messages(messages: list) -> str | None:
    for message in reversed(messages):
        if getattr(message, "kind", None) == "agent":
            payload = getattr(message, "protocolPayload", None) or {}
            if isinstance(payload, dict) and payload.get("type") == "manager_plan":
                return message.id
    for message in reversed(messages):
        if getattr(message, "kind", None) == "planning":
            return message.id
    return None


def _risk_assessment_row_to_record(row: m.RiskAssessmentRow) -> RiskAssessmentRecord:
    return RiskAssessmentRecord(
        id=row.id,
        stage=row.stage,  # type: ignore[arg-type]
        monitorAgent=row.monitor_agent,
        overallRiskLevel=row.overall_risk_level,  # type: ignore[arg-type]
        shouldBlock=row.should_block,
        summary=row.summary,
        target=row.target or {},
        findings=row.findings or [],
        requiredHumanActions=row.required_human_actions or [],
        checkedScopes=row.checked_scopes or [],
        monitorAgentId=row.monitor_agent_id,
        createdAt=row.assessed_at,
    )


def workflow_from_event_rows(
    step_rows: list[m.EventWorkflowStepRow],
    edge_rows: list[m.EventWorkflowEdgeRow],
) -> tuple[list[WorkflowStep], list[WorkflowEdgeView]]:
    steps = sorted(step_rows, key=lambda r: r.sort_order)
    edges = sorted(edge_rows, key=lambda r: r.sort_order)
    return (
        normalize_workflow_steps([_workflow_step_row_to_step(row) for row in steps]),
        [
            WorkflowEdgeView(
                fromNodeId=edge.from_node_id,
                toNodeId=edge.to_node_id,
                kind=edge.kind,  # type: ignore[arg-type]
                condition=edge.condition,
                label=edge.label,
            )
            for edge in edges
        ],
    )


def messages_from_rows(rows: list[m.MessageRow]) -> list[Message]:
    ordered = sorted(rows, key=lambda r: r.sort_index)
    return parse_messages([merge_message_row_dict(row) for row in ordered])


def staged_files_from_rows(rows: list[m.EventStagedFileRow]) -> list[FileItem]:
    return [_file_row_to_item(row) for row in rows]


def event_row_to_core_record(
    event: m.EventRow,
    *,
    planning_messages: list[Message] | None = None,
) -> EventRecord:
    """Build a minimal EventRecord for split-read core (no workflow/files/messages bodies)."""
    lifecycle = EventLifecycle(event.lifecycle)
    summary = build_event_summary(
        event_id=event.id,
        title=event.title,
        lifecycle=lifecycle,
        created_at=dt_to_api_str(event.created_at),
        updated_at=dt_to_api_str(event.updated_at),
        created_by_user_id=event.created_by_user_id,
        data_source_id=event.data_source_id,
        risk_monitor_mode=event.risk_monitor_mode or "strict",  # type: ignore[arg-type]
        auto_proceed_enabled=bool(event.auto_proceed_enabled),
    )
    members = sorted(event.members, key=lambda r: r.sort_order)
    messages = planning_messages or []
    record = EventRecord(
        summary=summary,
        lifecycle=lifecycle,
        members=[_member_row_to_member(row) for row in members],
        workflow=[],
        files=[],
        messages=[],
        pending_human_actions=[pending_row_to_action(row) for row in event.pending_human_actions],
        workflow_runs=[
            WorkflowRunRecord.model_validate(_run_row_to_dict(run)) for run in event.workflow_runs
        ],
        audit_logs=[
            AuditLogRecord(
                action=log.action,
                at=log.at,
                actor=log.actor,
                payload=audit_row_to_payload(log),
            )
            for log in sorted(event.audit_logs, key=lambda row: row.id)
        ],
        confirmed=event.confirmed,
        manager_id=event.manager_id,
        risk_monitor_agent_id=event.risk_monitor_agent_id,
        risk_monitor_mode=event.risk_monitor_mode or "strict",  # type: ignore[arg-type]
        auto_proceed_enabled=bool(event.auto_proceed_enabled),
        guide_draft=event.guide_draft,
        created_by_user_id=event.created_by_user_id,
        data_source_id=event.data_source_id,
        workflow_id=event.workflow_id,
        participant_user_ids=_participant_user_ids_from_event(event),
    )
    record.planning_message_id = _planning_message_id_from_messages(messages)
    return record


def _participant_user_ids_from_event(event: m.EventRow) -> list[int]:
    rows = getattr(event, "event_participants", None) or []
    return sorted({int(row.user_id) for row in rows})


def event_row_to_record(event: m.EventRow) -> EventRecord:
    lifecycle = EventLifecycle(event.lifecycle)
    summary = build_event_summary(
        event_id=event.id,
        title=event.title,
        lifecycle=lifecycle,
        created_at=dt_to_api_str(event.created_at),
        updated_at=dt_to_api_str(event.updated_at),
        created_by_user_id=event.created_by_user_id,
        risk_monitor_mode=event.risk_monitor_mode or "strict",  # type: ignore[arg-type]
        auto_proceed_enabled=bool(event.auto_proceed_enabled),
    )
    members = sorted(event.members, key=lambda r: r.sort_order)
    steps = sorted(event.workflow_steps, key=lambda r: r.sort_order)
    edges = sorted(event.workflow_edges, key=lambda r: r.sort_order)
    messages = parse_messages(
        [merge_message_row_dict(row) for row in sorted(event.messages, key=lambda r: r.sort_index)]
    )
    risk_rows = sorted(event.risk_assessment_rows, key=lambda r: r.sort_order)
    risk_assessments = (
        [_risk_assessment_row_to_record(row) for row in risk_rows]
        if risk_rows
        else [
            RiskAssessmentRecord.model_validate(assessment)
            for assessment in (event.risk_assessments or [])
        ]
    )

    workflow_spec: WorkflowSpec | None = None
    if event.workflow_id:
        frozen = [s for s in event.workflow_specs if s.workflow_id == event.workflow_id]
        if frozen:
            latest = max(frozen, key=lambda s: s.version)
            if latest.status in ("draft", "frozen"):
                workflow_spec = WorkflowSpec.model_validate(latest.spec)

    record = EventRecord(
        summary=summary,
        lifecycle=lifecycle,
        members=[_member_row_to_member(row) for row in members],
        workflow=normalize_workflow_steps([_workflow_step_row_to_step(row) for row in steps]),
        workflow_edges=[
            WorkflowEdgeView(
                fromNodeId=edge.from_node_id,
                toNodeId=edge.to_node_id,
                kind=edge.kind,  # type: ignore[arg-type]
                condition=edge.condition,
                label=edge.label,
            )
            for edge in edges
        ],
        files=[_file_row_to_item(row) for row in event.files],
        staged_files=[_file_row_to_item(row) for row in event.staged_files],
        messages=messages,
        confirmed=event.confirmed,
        manager_id=event.manager_id,
        candidate_agent_ids=[
            row.catalog_id
            for row in members
            if row.member_role == "agent" and row.catalog_id != event.risk_monitor_agent_id
        ],
        risk_monitor_agent_id=event.risk_monitor_agent_id,
        risk_monitor_mode=event.risk_monitor_mode or "strict",  # type: ignore[arg-type]
        auto_proceed_enabled=bool(event.auto_proceed_enabled),
        risk_assessments=risk_assessments,
        pending_human_actions=[pending_row_to_action(row) for row in event.pending_human_actions],
        execution_cancel_requested=event.execution_cancel_requested,
        guide_draft=event.guide_draft,
        created_by_user_id=event.created_by_user_id,
        data_source_id=event.data_source_id,
        workflow_spec=workflow_spec,
        workflow_id=event.workflow_id,
        workflow_specs=[
            WorkflowSpecRecord(
                workflow_id=spec.workflow_id,
                version=spec.version,
                status=spec.status,  # type: ignore[arg-type]
                spec=WorkflowSpec.model_validate(spec.spec),
                parent_version=spec.parent_version,
            )
            for spec in event.workflow_specs
        ],
        workflow_runs=[WorkflowRunRecord.model_validate(_run_row_to_dict(run)) for run in event.workflow_runs],
        agent_sessions={
            row.agent_id: AgentSessionRecord(
                agent_id=row.agent_id,
                session_id=row.session_id,
                user_id=row.user_id,
                channel=row.channel,
                created_at=dt_to_api_str(row.created_at),
                updated_at=dt_to_api_str(row.updated_at),
                last_context_stable_digest=row.last_context_stable_digest,
                last_context_node_id=row.last_context_node_id,
            )
            for row in event.agent_sessions
        },
        audit_logs=[
            AuditLogRecord(
                action=log.action,
                at=log.at,
                actor=log.actor,
                payload=audit_row_to_payload(log),
            )
            for log in event.audit_logs
        ],
        participant_user_ids=_participant_user_ids_from_event(event),
    )
    record.planning_message_id = _planning_message_id_from_messages(messages)
    return record


def event_row_to_workflow_dashboard_record(event: m.EventRow) -> WorkflowDashboardRecord:
    lifecycle = EventLifecycle(event.lifecycle)
    summary = build_event_summary(
        event_id=event.id,
        title=event.title,
        lifecycle=lifecycle,
        created_at=dt_to_api_str(event.created_at),
        updated_at=dt_to_api_str(event.updated_at),
        created_by_user_id=event.created_by_user_id,
        data_source_id=event.data_source_id,
        risk_monitor_mode=event.risk_monitor_mode or "strict",  # type: ignore[arg-type]
    )
    steps = sorted(event.workflow_steps, key=lambda row: row.sort_order)
    edges = sorted(event.workflow_edges, key=lambda row: row.sort_order)
    return WorkflowDashboardRecord(
        event_id=event.id,
        lifecycle=lifecycle,
        summary=summary,
        workflow=normalize_workflow_steps([_workflow_step_row_to_step(row) for row in steps]),
        workflow_edges=[
            WorkflowEdgeView(
                fromNodeId=edge.from_node_id,
                toNodeId=edge.to_node_id,
                kind=edge.kind,  # type: ignore[arg-type]
                condition=edge.condition,
                label=edge.label,
            )
            for edge in edges
        ],
        workflow_specs=[
            WorkflowSpecRecord(
                workflow_id=spec.workflow_id,
                version=spec.version,
                status=spec.status,  # type: ignore[arg-type]
                spec=WorkflowSpec.model_validate(spec.spec),
                parent_version=spec.parent_version,
            )
            for spec in event.workflow_specs
        ],
        workflow_runs=[
            WorkflowRunRecord.model_validate(_run_row_to_dict(run)) for run in event.workflow_runs
        ],
        audit_logs=[
            AuditLogRecord(
                action=log.action,
                at=log.at,
                actor=log.actor,
                payload=audit_row_to_payload(log),
            )
            for log in sorted(event.audit_logs, key=lambda row: row.id)
        ],
    )


def event_row_to_digital_workers_dashboard_record(
    event: m.EventRow,
    *,
    agent_messages: list[AgentMessageSlice] | None = None,
) -> DigitalWorkersDashboardRecord:
    lifecycle = EventLifecycle(event.lifecycle)
    summary = build_event_summary(
        event_id=event.id,
        title=event.title,
        lifecycle=lifecycle,
        created_at=dt_to_api_str(event.created_at),
        updated_at=dt_to_api_str(event.updated_at),
        created_by_user_id=event.created_by_user_id,
        data_source_id=event.data_source_id,
        risk_monitor_mode=event.risk_monitor_mode or "strict",  # type: ignore[arg-type]
    )
    steps = sorted(event.workflow_steps, key=lambda row: row.sort_order)
    return DigitalWorkersDashboardRecord(
        event_id=event.id,
        lifecycle=lifecycle,
        summary=summary,
        risk_monitor_agent_id=event.risk_monitor_agent_id,
        workflow=normalize_workflow_steps([_workflow_step_row_to_step(row) for row in steps]),
        workflow_runs=[
            WorkflowRunRecord.model_validate(_run_row_to_dict(run)) for run in event.workflow_runs
        ],
        audit_logs=[
            AuditLogRecord(
                action=log.action,
                at=log.at,
                actor=log.actor,
                payload=audit_row_to_payload(log),
            )
            for log in sorted(event.audit_logs, key=lambda row: row.id)
        ],
        members=[_member_row_to_member(row) for row in event.members],
        pending_human_actions=[
            pending_row_to_action(row) for row in event.pending_human_actions
        ],
        agent_messages=agent_messages or [],
    )


def event_row_to_risk_compliance_dashboard_record(event: m.EventRow) -> RiskComplianceDashboardRecord:
    return RiskComplianceDashboardRecord(
        event_id=event.id,
        title=event.title,
        lifecycle=event.lifecycle,
        risk_assessments=[
            _risk_assessment_row_to_record(row)
            for row in sorted(event.risk_assessment_rows, key=lambda row: row.sort_order)
        ],
        pending_human_actions=[
            pending_row_to_action(row) for row in event.pending_human_actions
        ],
        audit_logs=[
            AuditLogRecord(
                action=log.action,
                at=log.at,
                actor=log.actor,
                payload=audit_row_to_payload(log),
            )
            for log in sorted(event.audit_logs, key=lambda row: row.id)
        ],
    )


def event_row_to_collaboration_files_dashboard_record(
    event: m.EventRow,
) -> CollaborationFilesDashboardRecord:
    messages: list[MessageDashboardSlice] = []
    for row in sorted(event.messages, key=lambda item: item.sort_index):
        if row.kind == "summary":
            continue
        messages.append(
            MessageDashboardSlice(
                id=row.id,
                kind=row.kind,
                message_at=row.message_at,
            )
        )
    return CollaborationFilesDashboardRecord(
        event_id=event.id,
        messages=messages,
        files=[
            FileDashboardSlice(
                file_id=row.file_id,
                ext=(row.ext or "other").lower(),
                source=row.source or "upload",
                byte_size=row.byte_size,
            )
            for row in event.files
        ],
        staged_file_count=len(event.staged_files),
        audit_logs=[
            AuditLogRecord(
                action=log.action,
                at=log.at,
                actor=log.actor,
                payload=audit_row_to_payload(log),
            )
            for log in sorted(event.audit_logs, key=lambda item: item.id)
        ],
    )


def event_row_to_human_in_loop_dashboard_record(
    event: m.EventRow,
    *,
    mention_messages: list[MentionMessageSlice] | None = None,
) -> HumanInLoopDashboardRecord:
    return HumanInLoopDashboardRecord(
        event_id=event.id,
        pending_human_actions=[
            pending_row_to_action(row) for row in event.pending_human_actions
        ],
        audit_logs=[
            AuditLogRecord(
                action=log.action,
                at=log.at,
                actor=log.actor,
                payload=audit_row_to_payload(log),
            )
            for log in sorted(event.audit_logs, key=lambda row: row.id)
        ],
        participant_user_ids=_participant_user_ids_from_event(event),
        mention_messages=mention_messages or [],
    )


def participants_from_record(record: EventRecord) -> list[m.EventParticipantRow]:
    event_id = record.summary.id
    return [
        m.EventParticipantRow(event_id=event_id, user_id=int(uid))
        for uid in record.participant_user_ids
    ]


def _run_outputs_for_api(raw: dict | None) -> dict[str, Any]:
    outputs = dict(raw or {})
    meta = outputs.pop("__workbench", None)
    if not isinstance(meta, dict):
        return outputs
    return outputs


def _run_workbench_meta(raw: dict | None) -> dict[str, Any]:
    outputs = raw or {}
    meta = outputs.get("__workbench")
    return meta if isinstance(meta, dict) else {}


def _run_row_to_dict(run: m.WorkflowRunRow) -> dict[str, Any]:
    meta = _run_workbench_meta(run.outputs)
    notified = meta.get("notifiedNodeMentionIds")
    converter_pipeline = meta.get("converterPipeline") is True
    return {
        "run_id": run.run_id,
        "workflow_id": run.workflow_id,
        "thread_id": run.thread_id,
        "spec_version": run.spec_version,
        "converter_pipeline": converter_pipeline,
        "status": run.status,
        "current_node_id": run.current_node_id,
        "paused_node_id": run.paused_node_id,
        "outputs": _run_outputs_for_api(run.outputs),
        "node_results": run.node_results,
        "node_user_guidance": run.node_user_guidance,
        "queued_user_guidance": run.queued_user_guidance,
        "notified_node_mention_ids": notified if isinstance(notified, list) else [],
        "resume_count": run.resume_count,
        "started_at": run.started_at,
        "ended_at": run.ended_at,
        "error": run.error,
    }


def _run_outputs_for_storage(run: WorkflowRunRecord) -> dict[str, Any]:
    outputs = dict(run.outputs)
    meta = dict(_run_workbench_meta(outputs))
    if run.notified_node_mention_ids:
        meta["notifiedNodeMentionIds"] = list(run.notified_node_mention_ids)
    elif "notifiedNodeMentionIds" in meta:
        meta.pop("notifiedNodeMentionIds", None)
    if run.converter_pipeline:
        meta["converterPipeline"] = True
    elif "converterPipeline" in meta:
        meta.pop("converterPipeline", None)
    if meta:
        outputs["__workbench"] = meta
    else:
        outputs.pop("__workbench", None)
    return outputs


def record_to_event_row(record: EventRecord) -> m.EventRow:
    summary = record.summary
    updated_str = summary.updatedAt or summary.createdAt
    return m.EventRow(
        id=summary.id,
        lifecycle=record.lifecycle.value,
        confirmed=record.confirmed,
        guide_draft=record.guide_draft,
        manager_id=record.manager_id,
        risk_monitor_agent_id=record.risk_monitor_agent_id,
        risk_monitor_mode=record.risk_monitor_mode,
        auto_proceed_enabled=record.auto_proceed_enabled,
        # Retained only as a legacy migration/fallback column; MySQL writes normalized child rows.
        risk_assessments=None,
        workflow_id=record.workflow_id,
        execution_cancel_requested=record.execution_cancel_requested,
        title=summary.title,
        created_by_user_id=record.created_by_user_id,
        data_source_id=record.data_source_id,
        created_at=api_str_to_dt_required(summary.createdAt),
        updated_at=api_str_to_dt_required(updated_str),
    )


def apply_member_row(existing: m.EventMemberRow, desired: m.EventMemberRow) -> None:
    existing.display_name = desired.display_name
    existing.tag = desired.tag
    existing.online = desired.online
    existing.sort_order = desired.sort_order


def new_workflow_step_row(event_id: str, step: WorkflowStep, sort_order: int) -> m.EventWorkflowStepRow:
    return m.EventWorkflowStepRow(
        event_id=event_id,
        step_id=step.id,
        sort_order=sort_order,
        time=step.time,
        title=step.title,
        description=step.desc,
        role=step.role,
        state=step.state,
        node_id=step.nodeId,
        agent_id=step.agentId,
        status_label=step.statusLabel,
        started_at=step.startedAt,
        completed_at=step.completedAt,
        latest_output=step.latestOutput,
        message_id=step.messageId,
    )


def apply_workflow_step_row(existing: m.EventWorkflowStepRow, step: WorkflowStep, sort_order: int) -> None:
    existing.sort_order = sort_order
    existing.time = step.time
    existing.title = step.title
    existing.description = step.desc
    existing.role = step.role
    existing.state = step.state
    existing.node_id = step.nodeId
    existing.agent_id = step.agentId
    existing.status_label = step.statusLabel
    existing.started_at = step.startedAt
    existing.completed_at = step.completedAt
    existing.latest_output = step.latestOutput
    existing.message_id = step.messageId


def new_workflow_edge_row(
    event_id: str, edge: WorkflowEdgeView, sort_order: int
) -> m.EventWorkflowEdgeRow:
    return m.EventWorkflowEdgeRow(
        event_id=event_id,
        from_node_id=edge.from_node_id,
        to_node_id=edge.to_node_id,
        kind=edge.kind,
        condition=edge.condition,
        label=edge.label,
        sort_order=sort_order,
    )


def apply_workflow_edge_row(
    existing: m.EventWorkflowEdgeRow, edge: WorkflowEdgeView, sort_order: int
) -> None:
    existing.condition = edge.condition
    existing.label = edge.label
    existing.sort_order = sort_order


def _file_fields(item: FileItem) -> dict:
    return {
        "name": item.name,
        "who": item.who,
        "when": item.when,
        "size": item.size,
        "ext": item.ext,
        "mime_type": item.mimeType,
        "byte_size": item.byteSize,
        "object_key": item.objectKey,
        "artifact_ref": item.artifactRef,
        "source": item.source,
        "description": item.description,
        "signed_download_url": item.signedDownloadUrl,
        "signed_url_expires_at": item.signedUrlExpiresAt,
        "oss_sync_state": item.ossSyncState,
    }


def new_file_row(event_id: str, item: FileItem) -> m.EventFileRow:
    return m.EventFileRow(event_id=event_id, file_id=item.id, **_file_fields(item))


def apply_file_row(existing: m.EventFileRow, item: FileItem) -> None:
    for key, value in _file_fields(item).items():
        setattr(existing, key, value)


def staged_file_row_values(event_id: str, item: FileItem) -> dict[str, object]:
    return {"event_id": event_id, "file_id": item.id, **_file_fields(item)}


def new_staged_file_row(event_id: str, item: FileItem) -> m.EventStagedFileRow:
    return m.EventStagedFileRow(**staged_file_row_values(event_id, item))


def apply_staged_file_row(existing: m.EventStagedFileRow, item: FileItem) -> None:
    for key, value in _file_fields(item).items():
        setattr(existing, key, value)


def _message_row_fields(message: Message, record: EventRecord) -> dict[str, Any]:
    raw = message.model_dump(by_alias=True)
    event_fallback = record.summary.updatedAt or record.summary.createdAt
    at_str = raw.get("at") or event_fallback
    return {
        "message_at": message_at_to_dt(at_str, event_fallback=event_fallback),
        "author": raw.get("author") or "Unknown",
        "author_role": raw.get("authorRole"),
        "payload": slim_message_payload(raw),
    }


def new_message_row(
    event_id: str, message: Message, sort_index: int, record: EventRecord
) -> m.MessageRow:
    fields = _message_row_fields(message, record)
    return m.MessageRow(
        id=message.id,
        event_id=event_id,
        kind=message.kind,
        sort_index=sort_index,
        **fields,
    )


def apply_message_row(
    existing: m.MessageRow, message: Message, sort_index: int, record: EventRecord
) -> None:
    fields = _message_row_fields(message, record)
    existing.kind = message.kind
    existing.sort_index = sort_index
    existing.message_at = fields["message_at"]
    existing.author = fields["author"]
    existing.author_role = fields["author_role"]
    existing.payload = fields["payload"]


def new_workflow_spec_row(event_id: str, spec: WorkflowSpecRecord) -> m.WorkflowSpecRow:
    return m.WorkflowSpecRow(
        workflow_id=spec.workflow_id,
        event_id=event_id,
        version=spec.version,
        status=spec.status,
        parent_version=spec.parent_version,
        spec=spec.spec.model_dump(),
    )


def apply_workflow_spec_row(existing: m.WorkflowSpecRow, spec: WorkflowSpecRecord) -> None:
    existing.status = spec.status
    existing.parent_version = spec.parent_version
    existing.spec = spec.spec.model_dump()


def new_workflow_run_row(event_id: str, run: WorkflowRunRecord) -> m.WorkflowRunRow:
    return m.WorkflowRunRow(
        run_id=run.run_id,
        event_id=event_id,
        workflow_id=run.workflow_id,
        thread_id=run.thread_id,
        spec_version=run.spec_version,
        status=run.status,
        current_node_id=run.current_node_id,
        paused_node_id=run.paused_node_id,
        outputs=_run_outputs_for_storage(run),
        node_results={
            k: (v.model_dump() if hasattr(v, "model_dump") else v)
            for k, v in run.node_results.items()
        },
        node_user_guidance={
            k: [g.model_dump() for g in v] for k, v in run.node_user_guidance.items()
        },
        queued_user_guidance=[g.model_dump() for g in run.queued_user_guidance],
        resume_count=run.resume_count,
        started_at=run.started_at,
        ended_at=run.ended_at,
        error=run.error,
    )


def apply_workflow_run_row(existing: m.WorkflowRunRow, run: WorkflowRunRecord) -> None:
    existing.workflow_id = run.workflow_id
    existing.thread_id = run.thread_id
    existing.spec_version = run.spec_version
    existing.status = run.status
    existing.current_node_id = run.current_node_id
    existing.paused_node_id = run.paused_node_id
    existing.outputs = _run_outputs_for_storage(run)
    existing.node_results = {
        k: (v.model_dump() if hasattr(v, "model_dump") else v)
        for k, v in run.node_results.items()
    }
    existing.node_user_guidance = {
        k: [g.model_dump() for g in v] for k, v in run.node_user_guidance.items()
    }
    existing.queued_user_guidance = [g.model_dump() for g in run.queued_user_guidance]
    existing.resume_count = run.resume_count
    existing.started_at = run.started_at
    existing.ended_at = run.ended_at
    existing.error = run.error


def new_agent_session_row(
    event_id: str, agent_id: str, session: AgentSessionRecord
) -> m.AgentSessionRow:
    row = m.AgentSessionRow(
        event_id=event_id,
        agent_id=agent_id,
        session_id=session.session_id,
        user_id=session.user_id,
        channel=session.channel,
        last_context_stable_digest=session.last_context_stable_digest,
        last_context_node_id=session.last_context_node_id,
    )
    row.created_at = api_str_to_dt_required(session.created_at)
    row.updated_at = api_str_to_dt_required(session.updated_at)
    return row


def apply_agent_session_row(existing: m.AgentSessionRow, session: AgentSessionRecord) -> None:
    existing.session_id = session.session_id
    existing.user_id = session.user_id
    existing.channel = session.channel
    existing.last_context_stable_digest = session.last_context_stable_digest
    existing.last_context_node_id = session.last_context_node_id


def new_pending_human_action_row(
    event_id: str, action: dict, index: int
) -> m.PendingHumanActionRow:
    action_id = action.get("id") or f"ha-{event_id}-{index}"
    fields = pending_action_to_row_fields(action)
    return m.PendingHumanActionRow(
        id=str(action_id),
        event_id=event_id,
        **fields,
    )


def apply_pending_human_action_row(
    existing: m.PendingHumanActionRow, action: dict, *, event_id: str
) -> None:
    fields = pending_action_to_row_fields(action)
    for key, value in fields.items():
        setattr(existing, key, value)
    existing.event_id = event_id


def _risk_assessment_row_fields(assessment: RiskAssessmentRecord, sort_order: int) -> dict[str, Any]:
    return {
        "sort_order": sort_order,
        "stage": assessment.stage,
        "monitor_agent_id": assessment.monitorAgentId,
        "monitor_agent": assessment.monitorAgent,
        "overall_risk_level": assessment.overallRiskLevel,
        "should_block": assessment.shouldBlock,
        "summary": assessment.summary,
        "target": assessment.target,
        "findings": [finding.model_dump() for finding in assessment.findings],
        "required_human_actions": [
            action.model_dump() for action in assessment.requiredHumanActions
        ],
        "checked_scopes": assessment.checkedScopes,
        "assessed_at": assessment.createdAt,
    }


def new_risk_assessment_row(
    event_id: str, assessment: RiskAssessmentRecord, sort_order: int
) -> m.RiskAssessmentRow:
    return m.RiskAssessmentRow(
        id=assessment.id,
        event_id=event_id,
        **_risk_assessment_row_fields(assessment, sort_order),
    )


def apply_risk_assessment_row(
    existing: m.RiskAssessmentRow, assessment: RiskAssessmentRecord, sort_order: int
) -> None:
    for key, value in _risk_assessment_row_fields(assessment, sort_order).items():
        setattr(existing, key, value)


def new_audit_log_row(event_id: str, log: AuditLogRecord) -> m.AuditLogRow:
    fields = audit_log_to_row_fields(log.payload)
    return m.AuditLogRow(
        event_id=event_id,
        action=log.action,
        at=log.at,
        actor=log.actor,
        **fields,
    )


def members_from_record(record: EventRecord) -> list[m.EventMemberRow]:
    rows: list[m.EventMemberRow] = []
    order = 0
    if record.manager_id:
        manager_member = next(
            (mem for mem in record.members if mem.role.lower() == "manager"),
            None,
        )
        rows.append(
            m.EventMemberRow(
                event_id=record.summary.id,
                member_role="manager",
                catalog_id=record.manager_id,
                display_name=manager_member.name if manager_member else "Manager",
                tag=manager_member.tag if manager_member else "",
                online=manager_member.online if manager_member else True,
                sort_order=order,
            )
        )
        order += 1
    agent_ids = record.candidate_agent_ids or [
        mem.id.removeprefix("m-")
        for mem in record.members
        if mem.role == "Agent" and mem.id.startswith("m-")
    ]
    agent_ids = list(agent_ids)
    if record.risk_monitor_agent_id and record.risk_monitor_agent_id not in agent_ids:
        agent_ids.append(record.risk_monitor_agent_id)
    agent_by_catalog = {
        (mem.id.removeprefix("m-") if mem.id.startswith("m-") else mem.id): mem
        for mem in record.members
        if mem.role == "Agent"
    }
    for catalog_id in agent_ids:
        mem = agent_by_catalog.get(catalog_id)
        rows.append(
            m.EventMemberRow(
                event_id=record.summary.id,
                member_role="agent",
                catalog_id=catalog_id,
                display_name=mem.name if mem else catalog_id,
                tag=mem.tag if mem else "",
                online=mem.online if mem else True,
                sort_order=order,
            )
        )
        order += 1
    return rows


def event_record_from_legacy_dict(item: dict[str, Any]) -> EventRecord:
    """Parse full event JSON (fixture / legacy dict layout)."""
    from linli_workbench.persistence.event_serialization import event_record_from_dict

    record = event_record_from_dict(item)
    record.summary = legacy_summary_from_dict(item["summary"])
    if "lifecycle" in item:
        record.lifecycle = EventLifecycle(item["lifecycle"])
    return record
