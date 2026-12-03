"""Targeted MySQL upserts for event aggregates (replaces hot-path full child sync)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from linli_workbench.domain.risk_monitoring import RiskAssessmentRecord
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.mappers import (
    apply_agent_session_row,
    apply_member_row,
    apply_pending_human_action_row,
    apply_risk_assessment_row,
    apply_workflow_edge_row,
    apply_workflow_run_row,
    apply_workflow_spec_row,
    apply_workflow_step_row,
    members_from_record,
    new_agent_session_row,
    new_audit_log_row,
    new_message_row,
    new_pending_human_action_row,
    new_risk_assessment_row,
    new_workflow_edge_row,
    new_workflow_run_row,
    new_workflow_spec_row,
    new_workflow_step_row,
    record_to_event_row,
    staged_file_row_values,
)
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import FileItem, Message

_T = TypeVar("_T")
_DEADLOCK_MAX_ATTEMPTS = 4
_DEADLOCK_BACKOFF_SECONDS = 0.05


def _is_deadlock_error(exc: BaseException) -> bool:
    if not isinstance(exc, OperationalError):
        return False
    orig = getattr(exc, "orig", None)
    if orig is not None and getattr(orig, "args", None):
        code = orig.args[0]
        if code == 1213:
            return True
    return "1213" in str(exc) and "Deadlock" in str(exc)


async def _run_with_deadlock_retry(
    operation: Callable[[], Awaitable[_T]],
    *,
    max_attempts: int = _DEADLOCK_MAX_ATTEMPTS,
) -> _T:
    last_error: OperationalError | None = None
    for attempt in range(max_attempts):
        try:
            return await operation()
        except OperationalError as exc:
            if not _is_deadlock_error(exc):
                raise
            last_error = exc
            if attempt < max_attempts - 1:
                await asyncio.sleep(_DEADLOCK_BACKOFF_SECONDS * (2**attempt))
    assert last_error is not None
    raise last_error


@dataclass
class PersistOptions:
    """Control which child collections are written in one flush."""

    replace_workflow_graph: bool = False
    sync_members: bool = True
    sync_messages: bool = True
    sync_workflow_steps: bool = True
    sync_workflow_edges: bool = True
    sync_files: bool = True
    sync_staged_files: bool = True
    sync_workflow_specs: bool = True
    sync_workflow_runs: bool = True
    sync_agent_sessions: bool = True
    sync_pending_human_actions: bool = False
    sync_risk_assessments: bool = True
    sync_audit_logs: bool = False
    sync_participants: bool = False


async def incremental_flush_async(
    event_id: str,
    record: EventRecord,
    *,
    options: PersistOptions | None = None,
) -> None:
    opts = options or PersistOptions()

    async def _flush() -> None:
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                await _flush_in_session(session, event_id, record, opts)

    await _run_with_deadlock_retry(_flush)


async def create_event_async(event_id: str, record: EventRecord) -> None:
    """Initial insert for a new event and all bootstrap children."""
    await incremental_flush_async(
        event_id,
        record,
        options=PersistOptions(replace_workflow_graph=True),
    )


async def _flush_in_session(
    session: AsyncSession,
    event_id: str,
    record: EventRecord,
    opts: PersistOptions,
) -> None:
    await session.merge(record_to_event_row(record))

    with session.no_autoflush:
        if opts.sync_members:
            await _sync_members(session, event_id, record)

        if opts.sync_participants:
            await _sync_participants(session, event_id, record)

        if opts.replace_workflow_graph:
            await _replace_workflow_graph(session, event_id, record)
        else:
            if opts.sync_workflow_steps:
                await _upsert_workflow_steps(session, event_id, record)
            if opts.sync_workflow_edges:
                await _upsert_workflow_edges(session, event_id, record)

        if opts.sync_messages:
            await _upsert_messages(session, event_id, record)

        if opts.sync_files:
            await _upsert_files(session, event_id, record)

        if opts.sync_staged_files:
            await _upsert_staged_files(session, event_id, record)

        if opts.sync_workflow_specs:
            await _upsert_workflow_specs(session, event_id, record)

        if opts.sync_workflow_runs:
            await _upsert_workflow_runs(session, event_id, record)

        if opts.sync_agent_sessions:
            await _upsert_agent_sessions(session, event_id, record)

        if opts.sync_pending_human_actions:
            await _upsert_pending_actions(session, event_id, record)

        if opts.sync_risk_assessments:
            await _upsert_risk_assessments(session, event_id, record)

        if opts.sync_audit_logs:
            await _replace_audit_logs(session, event_id, record)


async def patch_event_async(record: EventRecord) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.merge(record_to_event_row(record))


async def upsert_message_async(event_id: str, record: EventRecord, message: Message) -> None:
    sort_index = next((i for i, m in enumerate(record.messages) if m.id == message.id), len(record.messages))
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await _upsert_one_message(session, event_id, record, message, sort_index)


async def persist_node_boundary_async(
    event_id: str,
    record: EventRecord,
    *,
    message: Message,
    workflow_step_id: str | None,
    sync_run: bool = False,
) -> None:
    """Single transaction: one message row + optional workflow step (+ optional runs)."""
    sort_index = next(
        (i for i, m in enumerate(record.messages) if m.id == message.id),
        len(record.messages),
    )
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.merge(record_to_event_row(record))
            await _upsert_one_message(session, event_id, record, message, sort_index)
            if workflow_step_id:
                step = next((s for s in record.workflow if s.id == workflow_step_id), None)
                if step is not None:
                    step_sort = next(
                        (i for i, s in enumerate(record.workflow) if s.id == workflow_step_id),
                        0,
                    )
                    result = await session.execute(
                        select(m.EventWorkflowStepRow).where(
                            m.EventWorkflowStepRow.event_id == event_id,
                            m.EventWorkflowStepRow.step_id == workflow_step_id,
                        )
                    )
                    existing = result.scalar_one_or_none()
                    if existing is None:
                        session.add(new_workflow_step_row(event_id, step, step_sort))
                    else:
                        apply_workflow_step_row(existing, step, step_sort)
            if sync_run and record.workflow_runs:
                await _upsert_workflow_runs(session, event_id, record)


async def resolve_pending_human_action_async(
    event_id: str,
    action: dict,
    *,
    sort_index: int,
) -> None:
    """Persist resolved / updated fields for one pending human action."""
    await upsert_pending_human_action_async(event_id, action, sort_index=sort_index)


async def append_audit_log_async(event_id: str, log: AuditLogRecord) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            session.add(new_audit_log_row(event_id, log))


async def replace_workflow_graph_async(event_id: str, record: EventRecord) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.merge(record_to_event_row(record))
            await _replace_workflow_graph(session, event_id, record)


async def patch_workflow_step_async(
    event_id: str, record: EventRecord, step_id: str
) -> None:
    step = next((s for s in record.workflow if s.id == step_id), None)
    if step is None:
        return
    sort_index = next((i for i, s in enumerate(record.workflow) if s.id == step_id), 0)
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            result = await session.execute(
                select(m.EventWorkflowStepRow).where(
                    m.EventWorkflowStepRow.event_id == event_id,
                    m.EventWorkflowStepRow.step_id == step_id,
                )
            )
            existing = result.scalar_one_or_none()
            if existing is None:
                session.add(new_workflow_step_row(event_id, step, sort_index))
            else:
                apply_workflow_step_row(existing, step, sort_index)


async def upsert_workflow_specs_async(event_id: str, record: EventRecord) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.merge(record_to_event_row(record))
            await _upsert_workflow_specs(session, event_id, record)


async def upsert_workflow_runs_async(event_id: str, record: EventRecord) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.merge(record_to_event_row(record))
            await _upsert_workflow_runs(session, event_id, record)


async def _upsert_one_file_row(
    session: AsyncSession,
    event_id: str,
    item: FileItem,
) -> None:
    values = staged_file_row_values(event_id, item)
    file_cols = {key: value for key, value in values.items() if key not in ("event_id", "file_id")}
    insert_stmt = mysql_insert(m.EventFileRow).values(**values)
    stmt = insert_stmt.on_duplicate_key_update(
        **{col: insert_stmt.inserted[col] for col in file_cols}
    )
    await session.execute(stmt)


async def upsert_file_async(event_id: str, record: EventRecord, item: FileItem) -> None:
    del record

    async def _upsert() -> None:
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                await _upsert_one_file_row(session, event_id, item)

    await _run_with_deadlock_retry(_upsert)


async def delete_file_async(event_id: str, file_id: str) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.execute(
                delete(m.EventFileRow).where(
                    m.EventFileRow.event_id == event_id,
                    m.EventFileRow.file_id == file_id,
                )
            )


async def upsert_agent_session_async(
    event_id: str, record: EventRecord, agent_id: str
) -> None:
    session_rec = record.agent_sessions.get(agent_id)
    if session_rec is None:
        return
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            result = await session.execute(
                select(m.AgentSessionRow).where(
                    m.AgentSessionRow.event_id == event_id,
                    m.AgentSessionRow.agent_id == agent_id,
                )
            )
            existing = result.scalar_one_or_none()
            if existing is None:
                session.add(new_agent_session_row(event_id, agent_id, session_rec))
            else:
                apply_agent_session_row(existing, session_rec)


async def upsert_pending_human_action_async(
    event_id: str, action: dict, *, sort_index: int
) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            action_id = str(action.get("id") or f"ha-{event_id}-{sort_index}")
            result = await session.execute(
                select(m.PendingHumanActionRow).where(m.PendingHumanActionRow.id == action_id)
            )
            existing = result.scalar_one_or_none()
            if existing is None:
                session.add(new_pending_human_action_row(event_id, action, sort_index))
            else:
                apply_pending_human_action_row(existing, action, event_id=event_id)


async def append_risk_assessment_async(
    event_id: str, assessment: RiskAssessmentRecord, *, sort_index: int = 0
) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            result = await session.execute(
                select(m.RiskAssessmentRow).where(m.RiskAssessmentRow.id == assessment.id)
            )
            existing = result.scalar_one_or_none()
            if existing is None:
                session.add(new_risk_assessment_row(event_id, assessment, sort_index))
            else:
                apply_risk_assessment_row(existing, assessment, sort_index)


async def _sync_members(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    desired = members_from_record(record)
    result = await session.execute(
        select(m.EventMemberRow).where(m.EventMemberRow.event_id == event_id)
    )
    existing = {((r.member_role, r.catalog_id)): r for r in result.scalars().all()}
    seen: set[tuple[str, str]] = set()
    for row in desired:
        key = (row.member_role, row.catalog_id)
        seen.add(key)
        if key in existing:
            apply_member_row(existing[key], row)
        else:
            session.add(row)
    for key, row in existing.items():
        if key not in seen:
            await session.delete(row)


async def _sync_participants(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    desired_ids = {int(uid) for uid in record.participant_user_ids}
    result = await session.execute(
        select(m.EventParticipantRow).where(m.EventParticipantRow.event_id == event_id)
    )
    existing = {int(r.user_id): r for r in result.scalars().all()}
    for uid in desired_ids:
        if uid not in existing:
            session.add(m.EventParticipantRow(event_id=event_id, user_id=uid))
    for uid, row in existing.items():
        if uid not in desired_ids:
            await session.delete(row)


async def _replace_workflow_graph(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    desired_step_ids = {step.id for step in record.workflow}
    if desired_step_ids:
        await session.execute(
            delete(m.EventWorkflowStepRow).where(
                m.EventWorkflowStepRow.event_id == event_id,
                m.EventWorkflowStepRow.step_id.not_in(desired_step_ids),
            )
        )
    else:
        await session.execute(
            delete(m.EventWorkflowStepRow).where(m.EventWorkflowStepRow.event_id == event_id)
        )
    await _upsert_workflow_steps(session, event_id, record)

    desired_edge_keys = {
        (edge.from_node_id, edge.to_node_id, edge.kind) for edge in record.workflow_edges
    }
    result = await session.execute(
        select(m.EventWorkflowEdgeRow).where(m.EventWorkflowEdgeRow.event_id == event_id)
    )
    for row in result.scalars().all():
        key = (row.from_node_id, row.to_node_id, row.kind)
        if key not in desired_edge_keys:
            await session.delete(row)
    await _upsert_workflow_edges(session, event_id, record)


async def _upsert_workflow_steps(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for index, step in enumerate(record.workflow):
        result = await session.execute(
            select(m.EventWorkflowStepRow).where(
                m.EventWorkflowStepRow.event_id == event_id,
                m.EventWorkflowStepRow.step_id == step.id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            session.add(new_workflow_step_row(event_id, step, index))
        else:
            apply_workflow_step_row(existing, step, index)


async def _upsert_workflow_edges(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for index, edge in enumerate(record.workflow_edges):
        result = await session.execute(
            select(m.EventWorkflowEdgeRow).where(
                m.EventWorkflowEdgeRow.event_id == event_id,
                m.EventWorkflowEdgeRow.from_node_id == edge.from_node_id,
                m.EventWorkflowEdgeRow.to_node_id == edge.to_node_id,
                m.EventWorkflowEdgeRow.kind == edge.kind,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            session.add(new_workflow_edge_row(event_id, edge, index))
        else:
            apply_workflow_edge_row(existing, edge, index)


async def _upsert_messages(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    desired_ids = {message.id for message in record.messages}
    if desired_ids:
        await session.execute(
            delete(m.MessageRow).where(
                m.MessageRow.event_id == event_id,
                m.MessageRow.id.not_in(desired_ids),
            )
        )
    else:
        await session.execute(delete(m.MessageRow).where(m.MessageRow.event_id == event_id))
    for index, message in enumerate(record.messages):
        await _upsert_one_message(session, event_id, record, message, index)


async def _upsert_one_message(
    session: AsyncSession,
    event_id: str,
    record: EventRecord,
    message: Message,
    sort_index: int,
) -> None:
    row = new_message_row(event_id, message, sort_index, record)
    payload_cols = {
        "kind": row.kind,
        "sort_index": row.sort_index,
        "message_at": row.message_at,
        "author": row.author,
        "author_role": row.author_role,
        "payload": row.payload,
    }
    insert_stmt = mysql_insert(m.MessageRow).values(
        id=row.id,
        event_id=event_id,
        **payload_cols,
    )
    stmt = insert_stmt.on_duplicate_key_update(**payload_cols)
    await session.execute(stmt)


async def _upsert_files(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for item in record.files:
        await _upsert_one_file_row(session, event_id, item)
    desired_ids = {item.id for item in record.files}
    if desired_ids:
        await session.execute(
            delete(m.EventFileRow).where(
                m.EventFileRow.event_id == event_id,
                m.EventFileRow.file_id.not_in(desired_ids),
            )
        )
    else:
        await session.execute(delete(m.EventFileRow).where(m.EventFileRow.event_id == event_id))


async def _upsert_staged_files(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for item in record.staged_files:
        values = staged_file_row_values(event_id, item)
        file_cols = {k: v for k, v in values.items() if k not in ("event_id", "file_id")}
        insert_stmt = mysql_insert(m.EventStagedFileRow).values(**values)
        stmt = insert_stmt.on_duplicate_key_update(
            **{col: insert_stmt.inserted[col] for col in file_cols}
        )
        await session.execute(stmt)


async def _upsert_workflow_specs(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for spec in record.workflow_specs:
        result = await session.execute(
            select(m.WorkflowSpecRow).where(
                m.WorkflowSpecRow.event_id == event_id,
                m.WorkflowSpecRow.workflow_id == spec.workflow_id,
                m.WorkflowSpecRow.version == spec.version,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            session.add(new_workflow_spec_row(event_id, spec))
        else:
            apply_workflow_spec_row(existing, spec)


async def _upsert_workflow_runs(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for run in record.workflow_runs:
        result = await session.execute(
            select(m.WorkflowRunRow).where(m.WorkflowRunRow.run_id == run.run_id)
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            session.add(new_workflow_run_row(event_id, run))
        else:
            apply_workflow_run_row(existing, run)


async def _upsert_agent_sessions(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for agent_id, session_rec in record.agent_sessions.items():
        result = await session.execute(
            select(m.AgentSessionRow).where(
                m.AgentSessionRow.event_id == event_id,
                m.AgentSessionRow.agent_id == agent_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            session.add(new_agent_session_row(event_id, agent_id, session_rec))
        else:
            apply_agent_session_row(existing, session_rec)


async def _upsert_pending_actions(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    for index, action in enumerate(record.pending_human_actions):
        action_id = str(action.get("id") or f"ha-{event_id}-{index}")
        result = await session.execute(
            select(m.PendingHumanActionRow).where(m.PendingHumanActionRow.id == action_id)
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            session.add(new_pending_human_action_row(event_id, action, index))
        else:
            apply_pending_human_action_row(existing, action, event_id=event_id)


async def _upsert_risk_assessments(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    desired_ids = {assessment.id for assessment in record.risk_assessments}
    if desired_ids:
        await session.execute(
            delete(m.RiskAssessmentRow).where(
                m.RiskAssessmentRow.event_id == event_id,
                m.RiskAssessmentRow.id.not_in(desired_ids),
            )
        )
    else:
        await session.execute(
            delete(m.RiskAssessmentRow).where(m.RiskAssessmentRow.event_id == event_id)
        )
    for index, assessment in enumerate(record.risk_assessments):
        result = await session.execute(
            select(m.RiskAssessmentRow).where(m.RiskAssessmentRow.id == assessment.id)
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            session.add(new_risk_assessment_row(event_id, assessment, index))
        else:
            apply_risk_assessment_row(existing, assessment, index)


async def _replace_audit_logs(session: AsyncSession, event_id: str, record: EventRecord) -> None:
    await session.execute(delete(m.AuditLogRow).where(m.AuditLogRow.event_id == event_id))
    for log in record.audit_logs:
        session.add(new_audit_log_row(event_id, log))


async def upsert_staged_file_row_async(event_id: str, item: FileItem) -> None:
    values = staged_file_row_values(event_id, item)
    file_cols = {k: v for k, v in values.items() if k not in ("event_id", "file_id")}
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            insert_stmt = mysql_insert(m.EventStagedFileRow).values(**values)
            stmt = insert_stmt.on_duplicate_key_update(
                **{col: insert_stmt.inserted[col] for col in file_cols}
            )
            await session.execute(stmt)


async def delete_staged_file_row_async(event_id: str, file_id: str) -> None:
    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.execute(
                delete(m.EventStagedFileRow).where(
                    m.EventStagedFileRow.event_id == event_id,
                    m.EventStagedFileRow.file_id == file_id,
                )
            )


async def update_data_source_id_async(event_id: str, data_source_id: str | None) -> None:
    from sqlalchemy import update

    factory = get_async_session_factory()
    async with factory() as session:
        async with session.begin():
            await session.execute(
                update(m.EventRow)
                .where(m.EventRow.id == event_id)
                .values(data_source_id=data_source_id)
            )
