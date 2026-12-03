from __future__ import annotations

import logging
from dataclasses import dataclass

from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import AuditLogRecord, WorkflowRunRecord
from linli_workbench.persistence.memory_store import get_store, now_datetime, touch_event_activity
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import MessageAgent
from linli_workbench.services.orchestration.task_registry import execution_tasks
from linli_workbench.services.orchestration_service import OrchestrationService
from linli_workbench.services.workflow_projection_service import WorkflowProjectionService

logger = logging.getLogger(__name__)

RECOVERABLE_STATUSES = {"pending", "running"}
RUNNING_RESTART_ERROR = (
    "服务重启时检测到运行中的工作流；当前运行时未配置持久化 checkpoint，"
    "为避免重复执行外部工具，已标记为失败，请人工确认后重新发起。"
)


@dataclass(slots=True)
class WorkflowRecoveryResult:
    scanned: int = 0
    scheduled: int = 0
    marked_failed: int = 0
    skipped: int = 0


class WorkflowRecoveryService:
    """Reconcile workflow runs left unfinished by a previous process."""

    def __init__(self) -> None:
        self.store = get_store()
        self.orchestration = OrchestrationService()
        self.projection = WorkflowProjectionService()

    async def recover_unfinished_workflows(self) -> WorkflowRecoveryResult:
        event_ids = await self.store.list_unfinished_workflow_event_ids_async()
        result = WorkflowRecoveryResult(scanned=len(event_ids))
        for event_id in event_ids:
            try:
                action = await self._recover_event(event_id)
            except Exception:
                logger.exception("workflow recovery failed for event %s", event_id)
                result.skipped += 1
                continue
            if action == "scheduled":
                result.scheduled += 1
            elif action == "failed":
                result.marked_failed += 1
            else:
                result.skipped += 1
        if result.scanned:
            logger.info(
                "workflow recovery finished: scanned=%s scheduled=%s marked_failed=%s skipped=%s",
                result.scanned,
                result.scheduled,
                result.marked_failed,
                result.skipped,
            )
        return result

    async def _recover_event(self, event_id: str) -> str:
        run_id_to_schedule: str | None = None
        async with self.store.get_lock(event_id):
            record = await self.store.require_async(event_id)
            run = self._latest_unfinished_run(record)
            if run is None:
                return "skipped"
            if event_id in execution_tasks and not execution_tasks[event_id].done():
                return "skipped"
            if not self._can_schedule(record, run):
                await self._mark_failed_locked(
                    event_id,
                    record,
                    run,
                    reason=self._invalid_run_reason(record, run),
                    audit_action="workflow.recovery_failed",
                )
                return "failed"
            if run.status == "running":
                await self._mark_failed_locked(
                    event_id,
                    record,
                    run,
                    reason=RUNNING_RESTART_ERROR,
                    audit_action="workflow.recovery_marked_failed",
                )
                return "failed"

            record.execution_cancel_requested = False
            run.error = None
            run.ended_at = None
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="workflow.recovery_scheduled",
                    at=now_datetime(),
                    payload={"run_id": run.run_id, "status": run.status},
                ),
            )
            touch_event_activity(record)
            await self.store.persist_workflow_run_async(event_id, record)
            run_id_to_schedule = run.run_id

        self.orchestration.schedule_workflow(event_id, run_id_to_schedule)
        return "scheduled"

    @staticmethod
    def _latest_unfinished_run(record: EventRecord) -> WorkflowRunRecord | None:
        for run in reversed(record.workflow_runs):
            if run.status in RECOVERABLE_STATUSES:
                return run
        return None

    @staticmethod
    def _can_schedule(record: EventRecord, run: WorkflowRunRecord) -> bool:
        return (
            record.lifecycle == EventLifecycle.EXECUTING
            and record.workflow_spec is not None
            and bool(record.workflow_id)
            and run.workflow_id == record.workflow_id
        )

    @staticmethod
    def _invalid_run_reason(record: EventRecord, run: WorkflowRunRecord) -> str:
        if record.lifecycle != EventLifecycle.EXECUTING:
            return f"事件生命周期为 {record.lifecycle.value}，不允许恢复执行"
        if record.workflow_spec is None:
            return "事件缺少已确认 WorkflowSpec，无法恢复执行"
        if not record.workflow_id:
            return "事件缺少 workflow_id，无法恢复执行"
        if run.workflow_id != record.workflow_id:
            return "工作流运行记录与事件当前 workflow_id 不一致，无法恢复执行"
        return "工作流运行记录无法恢复"

    async def _mark_failed_locked(
        self,
        event_id: str,
        record: EventRecord,
        run: WorkflowRunRecord,
        *,
        reason: str,
        audit_action: str,
    ) -> None:
        run.status = "failed"
        run.error = reason
        run.ended_at = now_datetime()
        record.execution_cancel_requested = False
        interrupted_messages: list[MessageAgent] = []
        for message in record.messages:
            if isinstance(message, MessageAgent) and message.status == "running":
                message.status = "done"
                message.statusLabel = "已中断"
                message.summary = reason
                interrupted_messages.append(message)
        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action=audit_action,
                at=now_datetime(),
                payload={"run_id": run.run_id, "reason": reason},
            ),
        )
        touch_event_activity(record)
        await self.store.persist_workflow_milestone_async(event_id, record)
        for message in interrupted_messages:
            await self.store.persist_message_async(event_id, record, message)
        await self.projection.workflow_failed(event_id, reason)
