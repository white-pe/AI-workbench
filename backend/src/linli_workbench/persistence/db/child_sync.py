from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass
from typing import TypeVar

from sqlalchemy.ext.asyncio import AsyncSession

from linli_workbench.persistence.db import mappers
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.records import EventRecord

K = TypeVar("K", bound=Hashable)
TExisting = TypeVar("TExisting")
TDesired = TypeVar("TDesired")


async def sync_by_key(
    session: AsyncSession,
    existing_rows: Iterable[TExisting],
    desired_items: Iterable[TDesired],
    *,
    existing_key_fn: Callable[[TExisting], K],
    desired_key_fn: Callable[[TDesired], K],
    apply_update: Callable[[TExisting, TDesired], None],
    build_new: Callable[[TDesired], TExisting],
) -> None:
    existing_map = {existing_key_fn(row): row for row in existing_rows}
    seen: set[K] = set()
    for item in desired_items:
        key = desired_key_fn(item)
        seen.add(key)
        if key in existing_map:
            apply_update(existing_map[key], item)
        else:
            session.add(build_new(item))
    for key, row in existing_map.items():
        if key not in seen:
            await session.delete(row)


@dataclass
class ChildRowsSnapshot:
    members: list[m.EventMemberRow]
    participants: list[m.EventParticipantRow]
    workflow_steps: list[m.EventWorkflowStepRow]
    workflow_edges: list[m.EventWorkflowEdgeRow]
    files: list[m.EventFileRow]
    staged_files: list[m.EventStagedFileRow]
    messages: list[m.MessageRow]
    workflow_specs: list[m.WorkflowSpecRow]
    workflow_runs: list[m.WorkflowRunRow]
    agent_sessions: list[m.AgentSessionRow]
    pending_human_actions: list[m.PendingHumanActionRow]
    risk_assessments: list[m.RiskAssessmentRow]
    audit_logs: list[m.AuditLogRow]


async def sync_all_children(  # test fixtures / save_full_async only — not request hot path
    session: AsyncSession,
    event_id: str,
    record: EventRecord,
    existing: ChildRowsSnapshot,
) -> None:
    desired_members = mappers.members_from_record(record)
    member_key = lambda row: (row.member_role, row.catalog_id)
    await sync_by_key(
        session,
        existing.members,
        desired_members,
        existing_key_fn=member_key,
        desired_key_fn=member_key,
        apply_update=mappers.apply_member_row,
        build_new=lambda _row: _row,
    )

    desired_participants = mappers.participants_from_record(record)
    await sync_by_key(
        session,
        existing.participants,
        desired_participants,
        existing_key_fn=lambda row: int(row.user_id),
        desired_key_fn=lambda row: int(row.user_id),
        apply_update=lambda _existing, _desired: None,
        build_new=lambda row: row,
    )

    desired_steps = [
        (index, step) for index, step in enumerate(record.workflow)
    ]
    await sync_by_key(
        session,
        existing.workflow_steps,
        desired_steps,
        existing_key_fn=lambda row: row.step_id,
        desired_key_fn=lambda item: item[1].id,
        apply_update=lambda row, item: mappers.apply_workflow_step_row(row, item[1], item[0]),
        build_new=lambda item: mappers.new_workflow_step_row(event_id, item[1], item[0]),
    )

    desired_edges = [
        (index, edge) for index, edge in enumerate(record.workflow_edges)
    ]
    edge_key = lambda edge: (edge.from_node_id, edge.to_node_id, edge.kind)
    await sync_by_key(
        session,
        existing.workflow_edges,
        desired_edges,
        existing_key_fn=edge_key,
        desired_key_fn=lambda item: edge_key(item[1]),
        apply_update=lambda row, item: mappers.apply_workflow_edge_row(row, item[1], item[0]),
        build_new=lambda item: mappers.new_workflow_edge_row(event_id, item[1], item[0]),
    )

    await sync_by_key(
        session,
        existing.files,
        record.files,
        existing_key_fn=lambda row: row.file_id,
        desired_key_fn=lambda item: item.id,
        apply_update=mappers.apply_file_row,
        build_new=lambda item: mappers.new_file_row(event_id, item),
    )

    await sync_by_key(
        session,
        existing.staged_files,
        record.staged_files,
        existing_key_fn=lambda row: row.file_id,
        desired_key_fn=lambda item: item.id,
        apply_update=mappers.apply_staged_file_row,
        build_new=lambda item: mappers.new_staged_file_row(event_id, item),
    )

    desired_messages = [
        (index, message) for index, message in enumerate(record.messages)
    ]
    await sync_by_key(
        session,
        existing.messages,
        desired_messages,
        existing_key_fn=lambda row: row.id,
        desired_key_fn=lambda item: item[1].id,
        apply_update=lambda row, item: mappers.apply_message_row(
            row, item[1], item[0], record
        ),
        build_new=lambda item: mappers.new_message_row(event_id, item[1], item[0], record),
    )

    spec_key = lambda spec: (spec.workflow_id, spec.version)
    await sync_by_key(
        session,
        existing.workflow_specs,
        record.workflow_specs,
        existing_key_fn=spec_key,
        desired_key_fn=spec_key,
        apply_update=mappers.apply_workflow_spec_row,
        build_new=lambda spec: mappers.new_workflow_spec_row(event_id, spec),
    )

    await sync_by_key(
        session,
        existing.workflow_runs,
        record.workflow_runs,
        existing_key_fn=lambda run: run.run_id,
        desired_key_fn=lambda run: run.run_id,
        apply_update=mappers.apply_workflow_run_row,
        build_new=lambda run: mappers.new_workflow_run_row(event_id, run),
    )

    desired_sessions = list(record.agent_sessions.items())
    await sync_by_key(
        session,
        existing.agent_sessions,
        desired_sessions,
        existing_key_fn=lambda row: row.agent_id,
        desired_key_fn=lambda item: item[0],
        apply_update=lambda row, item: mappers.apply_agent_session_row(row, item[1]),
        build_new=lambda item: mappers.new_agent_session_row(event_id, item[0], item[1]),
    )

    desired_actions = [
        (index, action) for index, action in enumerate(record.pending_human_actions)
    ]
    await sync_by_key(
        session,
        existing.pending_human_actions,
        desired_actions,
        existing_key_fn=lambda row: row.id,
        desired_key_fn=lambda item: str(
            item[1].get("id") or f"ha-{event_id}-{item[0]}"
        ),
        apply_update=lambda row, item: mappers.apply_pending_human_action_row(
            row, item[1], event_id=event_id
        ),
        build_new=lambda item: mappers.new_pending_human_action_row(event_id, item[1], item[0]),
    )

    desired_assessments = list(enumerate(record.risk_assessments))
    await sync_by_key(
        session,
        existing.risk_assessments,
        desired_assessments,
        existing_key_fn=lambda row: row.id,
        desired_key_fn=lambda item: item[1].id,
        apply_update=lambda row, item: mappers.apply_risk_assessment_row(row, item[1], item[0]),
        build_new=lambda item: mappers.new_risk_assessment_row(event_id, item[1], item[0]),
    )

    await _sync_audit_logs_append_only(session, event_id, record, existing.audit_logs)


async def _sync_audit_logs_append_only(
    session: AsyncSession,
    event_id: str,
    record: EventRecord,
    existing_rows: list[m.AuditLogRow],
) -> None:
    existing_sorted = sorted(existing_rows, key=lambda r: r.id)
    desired = record.audit_logs
    if len(desired) < len(existing_sorted):
        for row in existing_sorted[len(desired) :]:
            await session.delete(row)
    for index in range(len(existing_sorted), len(desired)):
        log = desired[index]
        session.add(mappers.new_audit_log_row(event_id, log))
