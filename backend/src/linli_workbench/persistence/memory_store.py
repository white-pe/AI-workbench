from __future__ import annotations

import asyncio
import contextvars
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

_task_records: contextvars.ContextVar[dict[str, EventRecord] | None] = contextvars.ContextVar(
    "task_event_records", default=None
)

from linli_workbench.core.config import get_settings
from linli_workbench.domain.state_machine import EventLifecycle, LIFECYCLE_LABELS, lifecycle_to_status
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.domain.workflow_steps import normalize_workflow_steps
from linli_workbench.persistence.db.event_incremental_writes import (
    PersistOptions,
    append_audit_log_async,
    create_event_async,
    delete_staged_file_row_async,
    incremental_flush_async,
    patch_event_async,
    persist_node_boundary_async,
    resolve_pending_human_action_async,
    update_data_source_id_async,
    upsert_message_async,
    upsert_pending_human_action_async,
    upsert_staged_file_row_async,
)
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.persistence.records import EventRecord
from linli_workbench.persistence.workflow_dashboard_record import WorkflowDashboardRecord
from linli_workbench.domain.execution_state import (
    compute_acceptance_eligible,
    resolve_planning_error,
    workflow_run_to_view,
    last_workflow_run,
)
from linli_workbench.persistence.summary_helpers import build_event_summary
from linli_workbench.schemas.workbench import EventDetail, EventDetailCore, EventSummary, FileItem, Message

if TYPE_CHECKING:
    from linli_workbench.persistence.repositories.mysql_event_repository import MysqlEventRepository


def resolve_updated_at(summary: EventSummary) -> str:
    return summary.updatedAt or summary.createdAt


def _pending_sort_index(record: EventRecord, action: dict) -> int:
    action_id = action.get("id")
    for index, item in enumerate(record.pending_human_actions):
        if item.get("id") == action_id:
            return index
    return max(len(record.pending_human_actions) - 1, 0)


def touch_event_activity(record: EventRecord) -> None:
    now = now_datetime()
    record.summary.updatedAt = now
    record.summary.lifecycle = record.lifecycle.value
    record.summary.status = lifecycle_to_status(record.lifecycle)  # type: ignore[assignment]
    record.summary.statusLabel = LIFECYCLE_LABELS[record.lifecycle]


class _ReentrantEventLock:
    """Per-event lock safe for nested ``async with store.get_lock`` / ``persist_async``."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._depth = 0

    async def __aenter__(self) -> _ReentrantEventLock:
        if self._depth == 0:
            await self._lock.acquire()
        self._depth += 1
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        self._depth -= 1
        if self._depth == 0:
            self._lock.release()


@dataclass
class MemoryStore:
    """Coordinates per-event locks and delegates persistence to MySQL incremental writes."""

    locks: dict[str, _ReentrantEventLock] = field(default_factory=dict)
    _thread_locks: dict[str, threading.RLock] = field(default_factory=dict)
    repository: MysqlEventRepository | None = None

    def _repo(self) -> MysqlEventRepository:
        if self.repository is None:
            from linli_workbench.core.exceptions import AppError

            raise AppError(
                "事件存储未初始化；请配置 DATABASE_URL",
                status_code=503,
            )
        return self.repository

    def _thread_lock(self, event_id: str) -> threading.RLock:
        if event_id not in self._thread_locks:
            self._thread_locks[event_id] = threading.RLock()
        return self._thread_locks[event_id]

    @contextmanager
    def hold_persist_lock(self, event_id: str):
        """Serialize MySQL writes across async and sync callers."""
        lock = self._thread_lock(event_id)
        lock.acquire()
        try:
            yield
        finally:
            lock.release()

    def get_lock(self, event_id: str) -> _ReentrantEventLock:
        if event_id not in self.locks:
            self.locks[event_id] = _ReentrantEventLock()
        return self.locks[event_id]

    @staticmethod
    def bind_task_record(event_id: str, record: EventRecord) -> None:
        """Hold in-memory record for the current asyncio task (orchestration / planning)."""
        bound = _task_records.get()
        if bound is None:
            bound = {}
            _task_records.set(bound)
        bound[event_id] = record

    @staticmethod
    def clear_task_record(event_id: str) -> None:
        bound = _task_records.get()
        if bound is not None:
            bound.pop(event_id, None)
            if not bound:
                _task_records.set(None)

    def get(self, event_id: str) -> EventRecord | None:
        """Sync read for legacy callers; prefer ``get_async`` in async code."""
        bound = _task_records.get()
        if bound is not None and event_id in bound:
            return bound[event_id]
        loaded = run_async(self.get_async(event_id))
        return loaded

    async def get_async(self, event_id: str) -> EventRecord | None:
        bound = _task_records.get()
        if bound is not None and event_id in bound:
            return bound[event_id]
        loaded = await self._repo().load_async(event_id)
        if loaded is not None:
            loaded.workflow = normalize_workflow_steps(loaded.workflow)
        return loaded

    def require(self, event_id: str) -> EventRecord:
        record = self.get(event_id)
        if record is None:
            from linli_workbench.core.exceptions import NotFoundError

            raise NotFoundError(f"事件 {event_id} 不存在")
        return record

    async def require_core_async(self, event_id: str) -> EventRecord:
        record = await self._repo().load_core_async(event_id)
        if record is None:
            from linli_workbench.core.exceptions import NotFoundError

            raise NotFoundError(f"事件 {event_id} 不存在")
        self.sync_summary(record)
        return record

    async def require_async(self, event_id: str) -> EventRecord:
        record = await self.get_async(event_id)
        if record is None:
            from linli_workbench.core.exceptions import NotFoundError

            raise NotFoundError(f"事件 {event_id} 不存在")
        return record

    def list_summaries(self, *, viewer_user_id: int | None = None) -> list[EventSummary]:
        return self._repo().list_summaries(viewer_user_id=viewer_user_id)

    def load_workflow_dashboard_records(
        self, event_ids: list[str]
    ) -> list[WorkflowDashboardRecord]:
        if not event_ids:
            return []
        return self._repo().load_workflow_dashboard_batch(event_ids)

    def load_digital_workers_dashboard_records(
        self, event_ids: list[str]
    ):
        from linli_workbench.persistence.digital_workers_dashboard_record import (
            DigitalWorkersDashboardRecord,
            digital_workers_dashboard_record_from_event,
        )

        if not event_ids:
            return []
        repo = self._repo()
        if hasattr(repo, "load_digital_workers_dashboard_batch"):
            return repo.load_digital_workers_dashboard_batch(event_ids)
        records: list[DigitalWorkersDashboardRecord] = []
        for event_id in event_ids:
            record = self.get(event_id)
            if record is not None:
                records.append(digital_workers_dashboard_record_from_event(record))
        return records

    def load_human_in_loop_dashboard_records(self, event_ids: list[str]):
        from linli_workbench.persistence.human_in_loop_dashboard_record import (
            HumanInLoopDashboardRecord,
            human_in_loop_dashboard_record_from_event,
        )

        if not event_ids:
            return []
        repo = self._repo()
        if hasattr(repo, "load_human_in_loop_dashboard_batch"):
            return repo.load_human_in_loop_dashboard_batch(event_ids)
        records: list[HumanInLoopDashboardRecord] = []
        for event_id in event_ids:
            record = self.get(event_id)
            if record is not None:
                records.append(human_in_loop_dashboard_record_from_event(record))
        return records

    def load_risk_compliance_dashboard_records(self, event_ids: list[str]):
        from linli_workbench.persistence.risk_compliance_dashboard_record import (
            RiskComplianceDashboardRecord,
            risk_compliance_dashboard_record_from_event,
        )

        if not event_ids:
            return []
        repo = self._repo()
        if hasattr(repo, "load_risk_compliance_dashboard_batch"):
            return repo.load_risk_compliance_dashboard_batch(event_ids)
        records: list[RiskComplianceDashboardRecord] = []
        for event_id in event_ids:
            record = self.get(event_id)
            if record is not None:
                records.append(risk_compliance_dashboard_record_from_event(record))
        return records

    def load_collaboration_files_dashboard_records(self, event_ids: list[str]):
        from linli_workbench.persistence.collaboration_files_dashboard_record import (
            CollaborationFilesDashboardRecord,
            collaboration_files_dashboard_record_from_event,
        )

        if not event_ids:
            return []
        repo = self._repo()
        if hasattr(repo, "load_collaboration_files_dashboard_batch"):
            return repo.load_collaboration_files_dashboard_batch(event_ids)
        records: list[CollaborationFilesDashboardRecord] = []
        for event_id in event_ids:
            record = self.get(event_id)
            if record is not None:
                records.append(collaboration_files_dashboard_record_from_event(record))
        return records

    def iter_records(self):
        for summary in self._repo().list_summaries():
            yield self.require(summary.id)

    async def list_unfinished_workflow_event_ids_async(self) -> list[str]:
        repo = self._repo()
        if hasattr(repo, "list_unfinished_workflow_event_ids_async"):
            return await repo.list_unfinished_workflow_event_ids_async()
        return [
            summary.id
            for summary in repo.list_summaries()
            if any(
                run.status in ("pending", "running")
                for run in (await self.require_async(summary.id)).workflow_runs
            )
        ]

    def count_events(self) -> int:
        return self._repo().count_events()

    def to_detail_core(self, record: EventRecord) -> EventDetailCore:
        summary = self._to_summary(record)
        return EventDetailCore(
            **summary.model_dump(),
            members=record.members,
            pendingHumanActions=record.pending_human_actions,
            planningMessageId=record.planning_message_id,
            lastWorkflowRun=workflow_run_to_view(last_workflow_run(record)),
            planningError=resolve_planning_error(record),
        )

    def to_detail(self, record: EventRecord) -> EventDetail:
        from linli_workbench.services.file_views import file_items_for_api

        from linli_workbench.persistence.event_serialization import messages_for_api

        return EventDetail(
            members=record.members,
            workflow=normalize_workflow_steps(record.workflow),
            workflowEdges=record.workflow_edges,
            files=file_items_for_api(record.summary.id, record.files),
            messages=messages_for_api(record.messages),
            pendingHumanActions=record.pending_human_actions,
            riskAssessments=record.risk_assessments,
            stagedFiles=record.staged_files,
            planningMessageId=record.planning_message_id,
            lastWorkflowRun=workflow_run_to_view(last_workflow_run(record)),
            planningError=resolve_planning_error(record),
        )

    def _to_summary(self, record: EventRecord) -> EventSummary:
        s = record.summary
        updated_at = resolve_updated_at(s)
        eligible = compute_acceptance_eligible(record)
        return build_event_summary(
            event_id=s.id,
            title=s.title,
            lifecycle=record.lifecycle,
            created_at=s.createdAt,
            updated_at=updated_at,
            acceptance_eligible=eligible,
            created_by_user_id=record.created_by_user_id,
            has_pending_human_action=any(
                not item.get("resolved") for item in record.pending_human_actions
            ),
            data_source_id=record.data_source_id,
            risk_monitor_mode=record.risk_monitor_mode,
            auto_proceed_enabled=record.auto_proceed_enabled,
        )

    def sync_summary(self, record: EventRecord) -> None:
        record.summary.lifecycle = record.lifecycle.value
        record.summary.status = lifecycle_to_status(record.lifecycle)  # type: ignore[assignment]
        record.summary.statusLabel = LIFECYCLE_LABELS[record.lifecycle]
        eligible = compute_acceptance_eligible(record)
        record.summary = record.summary.model_copy(
            update={
                "acceptance_eligible": eligible,
                "created_by_user_id": record.created_by_user_id,
                "has_pending_human_action": any(
                    not item.get("resolved") for item in record.pending_human_actions
                ),
                "data_source_id": record.data_source_id,
                "risk_monitor_mode": record.risk_monitor_mode,
                "auto_proceed_enabled": record.auto_proceed_enabled,
            }
        )

    async def create_event_async(self, record: EventRecord) -> None:
        event_id = record.summary.id
        record.workflow = normalize_workflow_steps(record.workflow)
        self.sync_summary(record)
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await create_event_async(event_id, record)

    async def append_audit_entry_async(
        self, event_id: str, record: EventRecord, log: AuditLogRecord
    ) -> None:
        record.audit_logs.append(log)
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await append_audit_log_async(event_id, log)

    async def append_audit_entries_async(
        self, event_id: str, record: EventRecord, logs: list[AuditLogRecord]
    ) -> None:
        if not logs:
            return
        record.audit_logs.extend(logs)
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                for log in logs:
                    await append_audit_log_async(event_id, log)

    async def upsert_pending_action_async(
        self, event_id: str, record: EventRecord, action: dict
    ) -> None:
        sort_index = _pending_sort_index(record, action)
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                self.sync_summary(record)
                await upsert_pending_human_action_async(event_id, action, sort_index=sort_index)
                await patch_event_async(record)

    async def upsert_pending_actions_async(
        self, event_id: str, record: EventRecord, actions: list[dict]
    ) -> None:
        if not actions:
            return
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                self.sync_summary(record)
                for action in actions:
                    sort_index = _pending_sort_index(record, action)
                    await upsert_pending_human_action_async(
                        event_id, action, sort_index=sort_index
                    )
                await patch_event_async(record)

    async def persist_async(
        self,
        event_id: str,
        record: EventRecord | None = None,
        *,
        options: PersistOptions | None = None,
        bind_record: bool = True,
    ) -> None:
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                rec = record if record is not None else await self.require_async(event_id)
                rec.workflow = normalize_workflow_steps(rec.workflow)
                self.sync_summary(rec)
                await incremental_flush_async(event_id, rec, options=options)
                if bind_record:
                    self.bind_task_record(event_id, rec)

    async def persist_node_start_async(
        self,
        event_id: str,
        record: EventRecord,
        message: Message,
        *,
        workflow_step_id: str | None = None,
    ) -> None:
        self.sync_summary(record)
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await persist_node_boundary_async(
                    event_id,
                    record,
                    message=message,
                    workflow_step_id=workflow_step_id,
                    sync_run=False,
                )
                self.bind_task_record(event_id, record)

    async def persist_node_end_async(
        self,
        event_id: str,
        record: EventRecord,
        message: Message,
        *,
        workflow_step_id: str | None = None,
        sync_run: bool = False,
    ) -> None:
        self.sync_summary(record)
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await persist_node_boundary_async(
                    event_id,
                    record,
                    message=message,
                    workflow_step_id=workflow_step_id,
                    sync_run=sync_run,
                )
                self.bind_task_record(event_id, record)

    async def resolve_pending_action_async(
        self, event_id: str, record: EventRecord, action: dict
    ) -> None:
        sort_index = _pending_sort_index(record, action)
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await resolve_pending_human_action_async(
                    event_id, action, sort_index=sort_index
                )
                self.sync_summary(record)
                await patch_event_async(record)

    async def persist_workflow_graph_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(replace_workflow_graph=True, sync_members=False),
        )

    async def persist_lifecycle_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
            ),
        )

    async def persist_event_scalars_async(self, event_id: str, record: EventRecord) -> None:
        """Event row only (execution flags, lifecycle scalars on workbench_events)."""
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
                sync_audit_logs=False,
            ),
        )

    async def persist_workflow_run_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=True,
                sync_agent_sessions=True,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
            ),
        )

    async def persist_pending_human_async(
        self, event_id: str, record: EventRecord, action: dict | None = None
    ) -> None:
        target = action
        if target is None and record.pending_human_actions:
            target = record.pending_human_actions[-1]
        if target is None:
            return
        await self.upsert_pending_action_async(event_id, record, target)
        await self.persist_workflow_run_async(event_id, record)

    async def persist_workflow_milestone_async(self, event_id: str, record: EventRecord) -> None:
        """Workflow completion / failure / pause: lifecycle, runs, audit, risk, pending."""
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=True,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=True,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=True,
            ),
        )

    async def persist_manager_clarification_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                replace_workflow_graph=True,
                sync_members=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_runs=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
                sync_messages=False,
                sync_workflow_specs=True,
                sync_agent_sessions=False,
            ),
        )

    async def persist_manager_plan_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                replace_workflow_graph=True,
                sync_members=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_runs=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
                sync_messages=True,
                sync_workflow_specs=True,
                sync_agent_sessions=True,
            ),
        )

    async def persist_planning_blocked_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=True,
            ),
        )

    async def persist_risk_assessment_async(
        self,
        event_id: str,
        record: EventRecord,
        *,
        pending_actions: list[dict] | None = None,
    ) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=True,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=True,
            ),
        )
        if pending_actions:
            await self.upsert_pending_actions_async(event_id, record, pending_actions)

    async def persist_workflow_specs_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=True,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
                sync_audit_logs=False,
            ),
        )

    async def persist_workflow_draft_review_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                replace_workflow_graph=False,
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=True,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=True,
            ),
        )

    async def persist_guide_submit_async(self, event_id: str, record: EventRecord) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=True,
                sync_participants=True,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=False,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
                sync_audit_logs=False,
            ),
        )

    async def persist_files_async(self, event_id: str, record: EventRecord | None = None) -> None:
        await self.persist_async(
            event_id,
            record=record,
            options=PersistOptions(
                sync_members=False,
                sync_messages=False,
                sync_workflow_steps=False,
                sync_workflow_edges=False,
                sync_files=True,
                sync_staged_files=False,
                sync_workflow_specs=False,
                sync_workflow_runs=False,
                sync_agent_sessions=False,
                sync_pending_human_actions=False,
                sync_risk_assessments=False,
                sync_audit_logs=False,
            ),
            bind_record=record is None,
        )

    async def persist_file_item_async(
        self,
        event_id: str,
        item: FileItem,
        *,
        record: EventRecord | None = None,
    ) -> None:
        """Upsert a single file row without sweeping sibling rows (hot-path ingest)."""
        from linli_workbench.persistence.db.event_incremental_writes import upsert_file_async

        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                rec = record if record is not None else await self.require_async(event_id)
                existing = next((row for row in rec.files if row.id == item.id), None)
                if existing is None:
                    rec.files.append(item)
                else:
                    index = rec.files.index(existing)
                    rec.files[index] = item
                self.sync_summary(rec)
                await upsert_file_async(event_id, rec, item)
                self.bind_task_record(event_id, rec)

    async def append_audit_async(self, event_id: str, record: EventRecord) -> None:
        """Persist the last in-memory audit entry (legacy sync callers)."""
        if not record.audit_logs:
            return
        log = record.audit_logs[-1]
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await append_audit_log_async(event_id, log)

    async def persist_message_async(
        self, event_id: str, record: EventRecord, message: Message
    ) -> None:
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                self.sync_summary(record)
                await upsert_message_async(event_id, record, message)
                await incremental_flush_async(
                    event_id,
                    record,
                    options=PersistOptions(
                        sync_members=False,
                        sync_messages=False,
                        sync_workflow_steps=False,
                        sync_workflow_edges=False,
                        sync_files=False,
                        sync_staged_files=False,
                        sync_workflow_specs=False,
                        sync_workflow_runs=False,
                        sync_agent_sessions=False,
                        sync_pending_human_actions=False,
                        sync_risk_assessments=False,
                        sync_audit_logs=False,
                    ),
                )
                await patch_event_async(record)

    async def persist_staged_file_async(self, event_id: str, item: FileItem) -> None:
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await upsert_staged_file_row_async(event_id, item)
                record = await self.require_async(event_id)
                touch_event_activity(record)
                await incremental_flush_async(
                    event_id,
                    record,
                    options=PersistOptions(
                        sync_members=False,
                        sync_messages=False,
                        sync_workflow_steps=False,
                        sync_workflow_edges=False,
                        sync_files=False,
                        sync_staged_files=False,
                        sync_workflow_specs=False,
                        sync_workflow_runs=False,
                        sync_agent_sessions=False,
                        sync_pending_human_actions=False,
                        sync_risk_assessments=False,
                        sync_audit_logs=False,
                    ),
                )

    async def delete_staged_file_async(self, event_id: str, file_id: str) -> None:
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                await delete_staged_file_row_async(event_id, file_id)
                record = await self.require_async(event_id)
                touch_event_activity(record)
                await incremental_flush_async(
                    event_id,
                    record,
                    options=PersistOptions(
                        sync_members=False,
                        sync_messages=False,
                        sync_workflow_steps=False,
                        sync_workflow_edges=False,
                        sync_files=False,
                        sync_staged_files=False,
                        sync_workflow_specs=False,
                        sync_workflow_runs=False,
                        sync_agent_sessions=False,
                        sync_pending_human_actions=False,
                        sync_risk_assessments=False,
                        sync_audit_logs=False,
                    ),
                )

    async def update_data_source_id_async(
        self, event_id: str, data_source_id: str | None, record: EventRecord
    ) -> None:
        record.data_source_id = data_source_id
        async with self.get_lock(event_id):
            with self.hold_persist_lock(event_id):
                self.sync_summary(record)
                await update_data_source_id_async(event_id, data_source_id)
                await incremental_flush_async(
                    event_id,
                    record,
                    options=PersistOptions(
                        sync_members=False,
                        sync_messages=False,
                        sync_workflow_steps=False,
                        sync_workflow_edges=False,
                        sync_files=False,
                        sync_staged_files=False,
                        sync_workflow_specs=False,
                        sync_workflow_runs=False,
                        sync_agent_sessions=False,
                        sync_pending_human_actions=False,
                        sync_risk_assessments=False,
                        sync_audit_logs=False,
                    ),
                )


_store: MemoryStore | None = None


def require_mysql_event_storage() -> None:
    settings = get_settings()
    if not settings.database_url:
        from linli_workbench.core.exceptions import AppError

        raise AppError("缺少 DATABASE_URL", status_code=503)


def create_event_repository() -> MysqlEventRepository:
    require_mysql_event_storage()
    from linli_workbench.persistence.repositories.mysql_event_repository import (
        MysqlEventRepository,
    )

    return MysqlEventRepository()


def get_store() -> MemoryStore:
    global _store
    if _store is None:
        _store = MemoryStore(repository=create_event_repository())
    return _store


def reset_store(*, dispose_engines: bool = True) -> None:
    global _store
    from linli_workbench.persistence.file_blob_store import reset_blob_store
    from linli_workbench.services.file_service import reset_file_service

    if dispose_engines and _store is not None:
        try:
            from linli_workbench.persistence.db.engine import dispose_all_loop_engines_sync

            dispose_all_loop_engines_sync()
        except Exception:
            pass
    _store = None
    reset_blob_store()
    reset_file_service()
    get_settings.cache_clear()


def now_time() -> str:
    return datetime.now().strftime("%H:%M")


def now_datetime() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")
