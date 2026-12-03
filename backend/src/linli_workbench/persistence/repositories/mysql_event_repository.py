from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.child_sync import ChildRowsSnapshot, sync_all_children
from linli_workbench.persistence.db.datetime_codec import dt_to_api_str
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.db import event_incremental_writes as event_writes
from linli_workbench.persistence.db.mappers import (
    event_row_to_core_record,
    event_row_to_digital_workers_dashboard_record,
    event_row_to_collaboration_files_dashboard_record,
    event_row_to_human_in_loop_dashboard_record,
    event_row_to_risk_compliance_dashboard_record,
    event_row_to_record,
    event_row_to_workflow_dashboard_record,
    messages_from_rows,
    record_to_event_row,
    staged_files_from_rows,
    workflow_from_event_rows,
)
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
)
from linli_workbench.persistence.risk_compliance_dashboard_record import RiskComplianceDashboardRecord
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.persistence.records import EventRecord
from linli_workbench.persistence.workflow_dashboard_record import WorkflowDashboardRecord
from linli_workbench.core.config import get_settings
from linli_workbench.persistence.summary_helpers import build_event_summary
from linli_workbench.persistence.user_event_scope import sqlalchemy_event_visible_filter
from linli_workbench.schemas.workbench import EventSummary, FileItem, Message, WorkflowEdgeView, WorkflowStep


class MysqlEventRepository:
    def load(self, event_id: str) -> EventRecord | None:
        return run_async(self._load(event_id))

    def load_all(self) -> dict[str, EventRecord]:
        return run_async(self._load_all())

    def save(self, event_id: str, record: EventRecord) -> None:
        run_async(self.save_async(event_id, record))

    def delete(self, event_id: str) -> None:
        run_async(self._delete(event_id))

    def list_summaries(self, *, viewer_user_id: int | None = None) -> list[EventSummary]:
        return run_async(self._list_summaries(viewer_user_id=viewer_user_id))

    def count_events(self) -> int:
        return run_async(self._count_events())

    def find_event_id_by_workflow_id(self, workflow_id: str) -> str | None:
        return run_async(self._find_event_id_by_workflow_id(workflow_id))

    def list_event_ids_by_catalog_agent(
        self,
        catalog_agent_id: str,
        *,
        lifecycle: EventLifecycle | None = None,
    ) -> list[str]:
        return run_async(self._list_event_ids_by_catalog_agent(catalog_agent_id, lifecycle=lifecycle))

    def list_orphan_guide_draft_ids(self) -> list[str]:
        return run_async(self._list_orphan_guide_draft_ids())

    def list_unfinished_workflow_event_ids(self) -> list[str]:
        return run_async(self._list_unfinished_workflow_event_ids())

    async def save_async(self, event_id: str, record: EventRecord) -> None:
        """Full incremental flush (hot path). Legacy admin/migration may use ``save_full_async``."""
        await event_writes.incremental_flush_async(event_id, record)

    async def save_full_async(self, event_id: str, record: EventRecord) -> None:
        """Test fixtures / manual repair only: full ``sync_all_children`` with orphan deletes.

        Do not call from request hot paths; use ``save_async`` / incremental writes instead.
        """
        await self._save(event_id, record)

    async def create_event_async(self, event_id: str, record: EventRecord) -> None:
        await event_writes.create_event_async(event_id, record)

    async def update_data_source_id_async(
        self, event_id: str, data_source_id: str | None
    ) -> None:
        await event_writes.update_data_source_id_async(event_id, data_source_id)

    async def upsert_staged_file_async(self, event_id: str, item: FileItem) -> None:
        await event_writes.upsert_staged_file_row_async(event_id, item)

    async def delete_staged_file_async(self, event_id: str, file_id: str) -> None:
        await event_writes.delete_staged_file_row_async(event_id, file_id)

    async def patch_event_async(self, record: EventRecord) -> None:
        await event_writes.patch_event_async(record)

    async def upsert_message_async(
        self, event_id: str, record: EventRecord, message: Message
    ) -> None:
        await event_writes.upsert_message_async(event_id, record, message)

    async def replace_workflow_graph_async(self, event_id: str, record: EventRecord) -> None:
        await event_writes.replace_workflow_graph_async(event_id, record)

    async def patch_workflow_step_async(
        self, event_id: str, record: EventRecord, step_id: str
    ) -> None:
        await event_writes.patch_workflow_step_async(event_id, record, step_id)

    async def upsert_workflow_specs_async(self, event_id: str, record: EventRecord) -> None:
        await event_writes.upsert_workflow_specs_async(event_id, record)

    async def upsert_workflow_runs_async(self, event_id: str, record: EventRecord) -> None:
        await event_writes.upsert_workflow_runs_async(event_id, record)

    async def upsert_file_async(
        self, event_id: str, record: EventRecord, item: FileItem
    ) -> None:
        await event_writes.upsert_file_async(event_id, record, item)

    async def delete_file_async(self, event_id: str, file_id: str) -> None:
        await event_writes.delete_file_async(event_id, file_id)

    async def upsert_agent_session_async(
        self, event_id: str, record: EventRecord, agent_id: str
    ) -> None:
        await event_writes.upsert_agent_session_async(event_id, record, agent_id)

    async def append_audit_log_async(self, event_id: str, log) -> None:
        await event_writes.append_audit_log_async(event_id, log)

    async def upsert_pending_human_action_async(
        self, event_id: str, action: dict, *, sort_index: int
    ) -> None:
        await event_writes.upsert_pending_human_action_async(
            event_id, action, sort_index=sort_index
        )

    async def resolve_pending_human_action_async(
        self, event_id: str, action: dict, *, sort_index: int
    ) -> None:
        await event_writes.resolve_pending_human_action_async(
            event_id, action, sort_index=sort_index
        )

    async def append_risk_assessment_async(
        self, event_id: str, assessment, *, sort_index: int = 0
    ) -> None:
        await event_writes.append_risk_assessment_async(
            event_id, assessment, sort_index=sort_index
        )

    async def load_async(self, event_id: str) -> EventRecord | None:
        return await self._load(event_id)

    async def load_core_async(self, event_id: str) -> EventRecord | None:
        return await self._load_core(event_id)

    async def load_messages_async(self, event_id: str) -> list[Message]:
        return await self._load_messages(event_id)

    async def load_workflow_async(
        self, event_id: str
    ) -> tuple[list[WorkflowStep], list[WorkflowEdgeView]]:
        return await self._load_workflow(event_id)

    async def load_staged_files_async(self, event_id: str) -> list[FileItem]:
        return await self._load_staged_files(event_id)

    async def delete_async(self, event_id: str) -> None:
        await self._delete(event_id)

    async def list_summaries_async(self, *, viewer_user_id: int | None = None) -> list[EventSummary]:
        return await self._list_summaries(viewer_user_id=viewer_user_id)

    async def count_events_async(self) -> int:
        return await self._count_events()

    async def find_event_id_by_workflow_id_async(self, workflow_id: str) -> str | None:
        return await self._find_event_id_by_workflow_id(workflow_id)

    async def list_orphan_guide_draft_ids_async(self) -> list[str]:
        return await self._list_orphan_guide_draft_ids()

    async def list_unfinished_workflow_event_ids_async(self) -> list[str]:
        return await self._list_unfinished_workflow_event_ids()

    def load_workflow_dashboard_batch(self, event_ids: list[str]) -> list[WorkflowDashboardRecord]:
        return run_async(self.load_workflow_dashboard_batch_async(event_ids))

    async def load_workflow_dashboard_batch_async(
        self, event_ids: list[str]
    ) -> list[WorkflowDashboardRecord]:
        if not event_ids:
            return []
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventRow)
                .where(m.EventRow.id.in_(event_ids))
                .options(
                    selectinload(m.EventRow.workflow_steps),
                    selectinload(m.EventRow.workflow_edges),
                    selectinload(m.EventRow.workflow_specs),
                    selectinload(m.EventRow.workflow_runs),
                    selectinload(m.EventRow.audit_logs),
                )
            )
            by_id = {
                row.id: event_row_to_workflow_dashboard_record(row)
                for row in result.scalars().all()
            }
        return [by_id[event_id] for event_id in event_ids if event_id in by_id]

    def load_digital_workers_dashboard_batch(
        self, event_ids: list[str]
    ) -> list[DigitalWorkersDashboardRecord]:
        return run_async(self.load_digital_workers_dashboard_batch_async(event_ids))

    async def load_digital_workers_dashboard_batch_async(
        self, event_ids: list[str]
    ) -> list[DigitalWorkersDashboardRecord]:
        if not event_ids:
            return []
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventRow)
                .where(m.EventRow.id.in_(event_ids))
                .options(
                    selectinload(m.EventRow.workflow_steps),
                    selectinload(m.EventRow.workflow_runs),
                    selectinload(m.EventRow.audit_logs),
                    selectinload(m.EventRow.members),
                    selectinload(m.EventRow.pending_human_actions),
                )
            )
            events = list(result.scalars().all())
            msg_result = await session.execute(
                select(m.MessageRow).where(
                    m.MessageRow.event_id.in_(event_ids),
                    m.MessageRow.kind == "agent",
                )
            )
            messages_by_event: dict[str, list[AgentMessageSlice]] = {eid: [] for eid in event_ids}
            for row in msg_result.scalars().all():
                parsed = messages_from_rows([row])
                if not parsed:
                    continue
                message = parsed[0]
                messages_by_event.setdefault(row.event_id, []).append(
                    AgentMessageSlice(
                        id=message.id,
                        agent_id=getattr(message, "agentId", None),
                        protocol_parse_status=getattr(message, "protocolParseStatus", None),
                    )
                )
            by_id = {
                event.id: event_row_to_digital_workers_dashboard_record(
                    event,
                    agent_messages=messages_by_event.get(event.id, []),
                )
                for event in events
            }
        return [by_id[event_id] for event_id in event_ids if event_id in by_id]

    def load_human_in_loop_dashboard_batch(
        self, event_ids: list[str]
    ) -> list[HumanInLoopDashboardRecord]:
        return run_async(self.load_human_in_loop_dashboard_batch_async(event_ids))

    async def load_human_in_loop_dashboard_batch_async(
        self, event_ids: list[str]
    ) -> list[HumanInLoopDashboardRecord]:
        if not event_ids:
            return []
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventRow)
                .where(m.EventRow.id.in_(event_ids))
                .options(
                    selectinload(m.EventRow.pending_human_actions),
                    selectinload(m.EventRow.audit_logs),
                    selectinload(m.EventRow.event_participants),
                )
            )
            events = list(result.scalars().all())
            msg_result = await session.execute(
                select(m.MessageRow).where(
                    m.MessageRow.event_id.in_(event_ids),
                    m.MessageRow.kind.in_(("user", "agent")),
                )
            )
            mentions_by_event: dict[str, list[MentionMessageSlice]] = {
                eid: [] for eid in event_ids
            }
            for row in msg_result.scalars().all():
                parsed = messages_from_rows([row])
                if not parsed:
                    continue
                message = parsed[0]
                mentions = getattr(message, "mentions", None) or []
                has_user = any(m.target_kind == "user" for m in mentions)
                mentions_by_event.setdefault(row.event_id, []).append(
                    MentionMessageSlice(
                        id=message.id,
                        kind=row.kind,
                        has_user_mention=has_user,
                    )
                )
            by_id = {
                event.id: event_row_to_human_in_loop_dashboard_record(
                    event,
                    mention_messages=mentions_by_event.get(event.id, []),
                )
                for event in events
            }
        return [by_id[event_id] for event_id in event_ids if event_id in by_id]

    def load_risk_compliance_dashboard_batch(
        self, event_ids: list[str]
    ) -> list[RiskComplianceDashboardRecord]:
        return run_async(self.load_risk_compliance_dashboard_batch_async(event_ids))

    async def load_risk_compliance_dashboard_batch_async(
        self, event_ids: list[str]
    ) -> list[RiskComplianceDashboardRecord]:
        if not event_ids:
            return []
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventRow)
                .where(m.EventRow.id.in_(event_ids))
                .options(
                    selectinload(m.EventRow.risk_assessment_rows),
                    selectinload(m.EventRow.pending_human_actions),
                    selectinload(m.EventRow.audit_logs),
                )
            )
            by_id = {
                event.id: event_row_to_risk_compliance_dashboard_record(event)
                for event in result.scalars().all()
            }
        return [by_id[event_id] for event_id in event_ids if event_id in by_id]

    def load_collaboration_files_dashboard_batch(
        self, event_ids: list[str]
    ) -> list[CollaborationFilesDashboardRecord]:
        return run_async(self.load_collaboration_files_dashboard_batch_async(event_ids))

    async def load_collaboration_files_dashboard_batch_async(
        self, event_ids: list[str]
    ) -> list[CollaborationFilesDashboardRecord]:
        if not event_ids:
            return []
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventRow)
                .where(m.EventRow.id.in_(event_ids))
                .options(
                    selectinload(m.EventRow.messages),
                    selectinload(m.EventRow.files),
                    selectinload(m.EventRow.staged_files),
                    selectinload(m.EventRow.audit_logs),
                )
            )
            by_id = {
                event.id: event_row_to_collaboration_files_dashboard_record(event)
                for event in result.scalars().all()
            }
        return [by_id[event_id] for event_id in event_ids if event_id in by_id]

    async def _load(self, event_id: str) -> EventRecord | None:
        factory = get_async_session_factory()
        async with factory() as session:
            event = await self._fetch_event(session, event_id)
            if event is None:
                return None
            return event_row_to_record(event)

    async def _load_core(self, event_id: str) -> EventRecord | None:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventRow)
                .where(m.EventRow.id == event_id)
                .options(
                    selectinload(m.EventRow.members),
                    selectinload(m.EventRow.event_participants),
                    selectinload(m.EventRow.pending_human_actions),
                    selectinload(m.EventRow.workflow_runs),
                    selectinload(m.EventRow.audit_logs),
                )
            )
            event = result.scalar_one_or_none()
            if event is None:
                return None
            msg_result = await session.execute(
                select(m.MessageRow)
                .where(
                    m.MessageRow.event_id == event_id,
                    m.MessageRow.kind.in_(("agent", "planning")),
                )
                .order_by(m.MessageRow.sort_index.desc())
            )
            planning_messages = messages_from_rows(list(msg_result.scalars().all()))
            return event_row_to_core_record(event, planning_messages=planning_messages)

    async def _load_messages(self, event_id: str) -> list[Message]:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.MessageRow)
                .where(m.MessageRow.event_id == event_id)
                .order_by(m.MessageRow.sort_index)
            )
            return messages_from_rows(list(result.scalars().all()))

    async def _load_workflow(
        self, event_id: str
    ) -> tuple[list[WorkflowStep], list[WorkflowEdgeView]]:
        factory = get_async_session_factory()
        async with factory() as session:
            steps_result = await session.execute(
                select(m.EventWorkflowStepRow)
                .where(m.EventWorkflowStepRow.event_id == event_id)
                .order_by(m.EventWorkflowStepRow.sort_order)
            )
            edges_result = await session.execute(
                select(m.EventWorkflowEdgeRow)
                .where(m.EventWorkflowEdgeRow.event_id == event_id)
                .order_by(m.EventWorkflowEdgeRow.sort_order)
            )
            return workflow_from_event_rows(
                list(steps_result.scalars().all()),
                list(edges_result.scalars().all()),
            )

    async def _load_staged_files(self, event_id: str) -> list[FileItem]:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventStagedFileRow).where(m.EventStagedFileRow.event_id == event_id)
            )
            return staged_files_from_rows(list(result.scalars().all()))

    async def _load_all(self) -> dict[str, EventRecord]:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(select(m.EventRow.id))
            ids = [row[0] for row in result.all()]
        records: dict[str, EventRecord] = {}
        for event_id in ids:
            loaded = await self._load(event_id)
            if loaded is not None:
                records[event_id] = loaded
        return records

    async def _save(self, event_id: str, record: EventRecord) -> None:
        """Migration/repair only — see ``save_full_async``."""
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                await session.merge(record_to_event_row(record))
                with session.no_autoflush:
                    existing = await self._load_child_rows(session, event_id)
                await sync_all_children(session, event_id, record, existing)

    async def _delete(self, event_id: str) -> None:
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                await session.execute(delete(m.EventRow).where(m.EventRow.id == event_id))

    async def _list_summaries(self, *, viewer_user_id: int | None = None) -> list[EventSummary]:
        factory = get_async_session_factory()
        settings = get_settings()
        async with factory() as session:
            stmt = select(m.EventRow).where(m.EventRow.guide_draft.is_(False))
            if viewer_user_id is not None:
                stmt = stmt.where(
                    sqlalchemy_event_visible_filter(
                        viewer_user_id,
                        default_user_id=settings.default_user_id,
                    )
                )
            result = await session.execute(stmt)
            rows = result.scalars().all()
            pending_result = await session.execute(
                select(m.PendingHumanActionRow.event_id)
                .where(m.PendingHumanActionRow.resolved.is_(False))
                .distinct()
            )
            pending_ids = {row[0] for row in pending_result.all()}
            return [
                build_event_summary(
                    event_id=row.id,
                    title=row.title,
                    lifecycle=EventLifecycle(row.lifecycle),
                    created_at=dt_to_api_str(row.created_at),
                    updated_at=dt_to_api_str(row.updated_at),
                    created_by_user_id=row.created_by_user_id,
                    has_pending_human_action=row.id in pending_ids,
                    risk_monitor_mode=row.risk_monitor_mode or "strict",  # type: ignore[arg-type]
                    auto_proceed_enabled=bool(row.auto_proceed_enabled),
                )
                for row in rows
            ]

    async def _count_events(self) -> int:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(select(func.count()).select_from(m.EventRow))
            return int(result.scalar_one())

    async def _find_event_id_by_workflow_id(self, workflow_id: str) -> str | None:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.EventRow.id).where(m.EventRow.workflow_id == workflow_id).limit(1)
            )
            row = result.first()
            if row is not None:
                return row[0]
            result = await session.execute(
                select(m.WorkflowSpecRow.event_id)
                .where(m.WorkflowSpecRow.workflow_id == workflow_id)
                .limit(1)
            )
            row = result.first()
            return row[0] if row else None

    async def _list_event_ids_by_catalog_agent(
        self,
        catalog_agent_id: str,
        *,
        lifecycle: EventLifecycle | None = None,
    ) -> list[str]:
        factory = get_async_session_factory()
        async with factory() as session:
            stmt = (
                select(m.EventMemberRow.event_id)
                .where(
                    m.EventMemberRow.member_role == "agent",
                    m.EventMemberRow.catalog_id == catalog_agent_id,
                )
                .distinct()
            )
            if lifecycle is not None:
                stmt = stmt.join(m.EventRow, m.EventRow.id == m.EventMemberRow.event_id).where(
                    m.EventRow.lifecycle == lifecycle.value
                )
            result = await session.execute(stmt)
            return [row[0] for row in result.all()]

    async def _list_orphan_guide_draft_ids(self) -> list[str]:
        factory = get_async_session_factory()
        async with factory() as session:
            drafts = await session.execute(
                select(m.EventRow.id).where(m.EventRow.guide_draft.is_(True))
            )
            orphan: list[str] = []
            for (event_id,) in drafts.all():
                has_user = await session.execute(
                    select(m.MessageRow.id)
                    .where(m.MessageRow.event_id == event_id, m.MessageRow.kind == "user_text")
                    .limit(1)
                )
                if has_user.first() is not None:
                    continue
                has_staged = await session.execute(
                    select(m.EventStagedFileRow.file_id)
                    .where(m.EventStagedFileRow.event_id == event_id)
                    .limit(1)
                )
                if has_staged.first() is not None:
                    continue
                orphan.append(event_id)
            return orphan

    async def _list_unfinished_workflow_event_ids(self) -> list[str]:
        factory = get_async_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(m.WorkflowRunRow.event_id)
                .where(m.WorkflowRunRow.status.in_(("pending", "running")))
                .distinct()
            )
            return [row[0] for row in result.all()]

    async def _fetch_event(self, session: AsyncSession, event_id: str) -> m.EventRow | None:
        result = await session.execute(
            select(m.EventRow)
            .where(m.EventRow.id == event_id)
            .options(
                selectinload(m.EventRow.members),
                selectinload(m.EventRow.event_participants),
                selectinload(m.EventRow.workflow_steps),
                selectinload(m.EventRow.workflow_edges),
                selectinload(m.EventRow.files),
                selectinload(m.EventRow.staged_files),
                selectinload(m.EventRow.messages),
                selectinload(m.EventRow.workflow_specs),
                selectinload(m.EventRow.workflow_runs),
                selectinload(m.EventRow.agent_sessions),
                selectinload(m.EventRow.pending_human_actions),
                selectinload(m.EventRow.risk_assessment_rows),
                selectinload(m.EventRow.audit_logs),
            )
        )
        return result.scalar_one_or_none()

    async def _load_child_rows(self, session: AsyncSession, event_id: str) -> ChildRowsSnapshot:
        async def _scalars(model, order_by=None):
            stmt = select(model).where(model.event_id == event_id)
            if order_by is not None:
                stmt = stmt.order_by(*order_by)
            result = await session.execute(stmt)
            return list(result.scalars().all())

        return ChildRowsSnapshot(
            members=await _scalars(m.EventMemberRow, (m.EventMemberRow.sort_order,)),
            participants=await _scalars(m.EventParticipantRow),
            workflow_steps=await _scalars(
                m.EventWorkflowStepRow, (m.EventWorkflowStepRow.sort_order,)
            ),
            workflow_edges=await _scalars(
                m.EventWorkflowEdgeRow, (m.EventWorkflowEdgeRow.sort_order,)
            ),
            files=await _scalars(m.EventFileRow),
            staged_files=await _scalars(m.EventStagedFileRow),
            messages=await _scalars(m.MessageRow, (m.MessageRow.sort_index,)),
            workflow_specs=await _scalars(m.WorkflowSpecRow),
            workflow_runs=await _scalars(m.WorkflowRunRow),
            agent_sessions=await _scalars(m.AgentSessionRow),
            pending_human_actions=await _scalars(m.PendingHumanActionRow),
            risk_assessments=await _scalars(m.RiskAssessmentRow, (m.RiskAssessmentRow.sort_order,)),
            audit_logs=await _scalars(m.AuditLogRow, (m.AuditLogRow.id,)),
        )
