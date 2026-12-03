from __future__ import annotations

import asyncio
import logging

from linli_workbench.core.exceptions import ConflictError, WorkflowCancelledError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.memory_store import now_datetime, touch_event_activity
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.schemas.workbench import CancelExecutionResponse, MessageAgent

logger = logging.getLogger(__name__)

execution_tasks: dict[str, asyncio.Task] = {}


class TaskRegistryMixin:
    def schedule_planning(self, event_id: str, user_text: str) -> None:
        self._schedule_execution(event_id, self.generate_planning(event_id, user_text))

    def schedule_workflow(self, event_id: str, run_id: str | None = None) -> None:
        self._schedule_execution(event_id, self.execute_workflow(event_id, run_id))

    def _schedule_execution(self, event_id: str, coro) -> None:
        existing = execution_tasks.get(event_id)
        if existing and not existing.done():
            existing.cancel()

        service = self

        async def runner() -> None:
            try:
                async with service.store.get_lock(event_id):
                    record = await service.store.require_async(event_id)
                    record.execution_cancel_requested = False
                    await service.store.persist_event_scalars_async(event_id, record)
                await coro
            except WorkflowCancelledError:
                await service._handle_execution_cancelled(event_id)
            except asyncio.CancelledError:
                record = service.store.get(event_id)
                if record is not None and record.execution_cancel_requested:
                    await service._handle_execution_cancelled(event_id)
                raise
            except Exception as exc:
                logger.exception("execution task failed: %s", exc)

        task = asyncio.create_task(runner())

        def _cleanup(done: asyncio.Task) -> None:
            if execution_tasks.get(event_id) is done:
                execution_tasks.pop(event_id, None)

        execution_tasks[event_id] = task
        task.add_done_callback(_cleanup)

    def _current_user_key(self) -> str:
        user_id = get_current_user_id()
        if user_id is None:
            from linli_workbench.core.exceptions import AppError

            raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
        return str(user_id)

    async def cancel_execution(self, event_id: str) -> CancelExecutionResponse:
        async with self.store.get_lock(event_id):
            record = await self.store.require_async(event_id)
            if not self._can_cancel_execution(record):
                raise ConflictError("当前没有正在执行的智能体任务")
            record.execution_cancel_requested = True
            run = self._resolve_run(record, None)
            run_id = run.run_id if run else None
            if run and run.status in ("running", "pending"):
                run.status = "cancelled"
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="execution.cancel_requested",
                    at=now_datetime(),
                    actor="user",
                    payload={"run_id": run_id},
                ),
            )
            await self.store.persist_workflow_run_async(event_id, record)

        task = execution_tasks.get(event_id)
        if task and not task.done():
            task.cancel()

        await self._handle_execution_cancelled(event_id, run_id)

        return CancelExecutionResponse(
            status="cancelled",
            message="已终止当前执行",
            runId=run_id,
        )

    def _can_cancel_execution(self, record: EventRecord) -> bool:
        if record.lifecycle == EventLifecycle.ESTABLISHING:
            return True
        run = self._resolve_run(record, None)
        if run is not None and run.status in ("running", "pending"):
            return True
        return any(isinstance(message, MessageAgent) and message.status == "running" for message in record.messages)

    async def _raise_if_cancelled(self, event_id: str) -> None:
        record = await self.store.require_async(event_id)
        if record.execution_cancel_requested:
            raise WorkflowCancelledError()

    async def _handle_execution_cancelled(self, event_id: str, run_id: str | None = None) -> None:
        running_messages: list[MessageAgent] = []
        async with self.store.get_lock(event_id):
            record = await self.store.require_async(event_id)
            run = self._resolve_run(record, run_id)
            if run is not None and run.status not in ("completed", "failed"):
                run.status = "cancelled"
                run.ended_at = now_datetime()
            running_messages = [
                message
                for message in record.messages
                if isinstance(message, MessageAgent) and message.status == "running"
            ]
            record.execution_cancel_requested = False
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="execution.cancelled",
                    at=now_datetime(),
                    actor="user",
                    payload={"run_id": run.run_id if run else None},
                ),
            )
            self.store.sync_summary(record)
            await self.store.persist_workflow_run_async(event_id, record)

        for message in running_messages:
            workflow_node_id = message.nodeId if message.nodeId and message.nodeId != "manager" else None
            await self.projection.stream_completed(
                event_id,
                message_id=message.id,
                final_summary="用户已终止执行",
                status="done",
                status_label="已终止",
                workflow_node_id=workflow_node_id,
                workflow_step_state="pending",
            )
            if workflow_node_id:
                record = await self.store.require_async(event_id)
                await self.ws.broadcast(
                    event_id,
                    "workflow.updated",
                    [step.model_dump() for step in record.workflow],
                )

        async with self.store.get_lock(event_id):
            record = await self.store.require_async(event_id)
            touch_event_activity(record)
            self.store.sync_summary(record)
            await self.store.persist_lifecycle_async(event_id, record)
            await self.ws.broadcast(event_id, "event.updated", api_dict(self.store._to_summary(record)))

