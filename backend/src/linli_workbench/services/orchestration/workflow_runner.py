from __future__ import annotations

import asyncio
import logging

from langgraph.checkpoint.memory import MemorySaver

from linli_workbench.core.exceptions import WorkflowCancelledError
from linli_workbench.domain.state_machine import EventLifecycle, EventStateMachine
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.memory_store import now_datetime, touch_event_activity
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.schemas.workbench import MessageUserText
from linli_workbench.services.human_confirmation.service import HumanConfirmationService
from linli_workbench.observability.tracing import trace_span
from linli_workbench.services.orchestration.types import GraphState

logger = logging.getLogger(__name__)


class WorkflowRunnerMixin:
    async def execute_workflow(self, event_id: str, run_id: str | None = None) -> None:
        async with trace_span("workflow.execute", eventId=event_id, runId=run_id):
            try:
                record = await self.store.require_async(event_id)
                spec = record.workflow_spec
                if spec is None:
                    return
                self.store.bind_task_record(event_id, record)

                async with self.store.get_lock(event_id):
                    run = self._resolve_run(record, run_id)
                    if run:
                        run.status = "running"
                        run.started_at = run.started_at or now_datetime()
                        run.ended_at = None
                        run.error = None
                    start_node_id = run.paused_node_id if run and run.paused_node_id else None
                    graph = self._build_graph(spec, start_node_id=start_node_id)
                    checkpointer = MemorySaver()
                    compiled = graph.compile(checkpointer=checkpointer)
                    config = {"configurable": {"thread_id": run.thread_id if run else event_id}}
                    task_text = next(
                        (m.text for m in record.messages if isinstance(m, MessageUserText)),
                        record.summary.title,
                    )
                    await self.store.persist_workflow_run_async(event_id, record)

                if run and run.resume_count > 0 and start_node_id:
                    retry_assessment = await self.risk_monitor.assess(
                        record,
                        stage="execution_retry",
                        target={"kind": "workflow_retry", "nodeId": start_node_id, "runId": run.run_id},
                        context={
                            "state": self._state_snapshot(record, start_node_id),
                            "priorOutputs": run.outputs,
                        },
                        node_id=start_node_id,
                    )
                    if retry_assessment is not None and retry_assessment.shouldBlock:
                        run.status = "paused"
                        run.paused_node_id = start_node_id
                        await self.store.persist_workflow_run_async(event_id, record)
                        await self.projection.broadcast_pending_actions(event_id)
                        return
                await compiled.ainvoke(
                    GraphState(
                        event_id=event_id,
                        task_text=task_text,
                        outputs=run.outputs if run else {},
                        current_node_id=start_node_id,
                    ),
                    config=config,
                )
                async with self.store.get_lock(event_id):
                    record = await self.store.require_async(event_id)
                    run = self._resolve_run(record, run_id)
                    if self._unresolved_human_actions(record):
                        if run:
                            run.status = "paused"
                        await self.store.append_audit_entry_async(
                            event_id,
                            record,
                            AuditLogRecord(
                                action="workflow.paused",
                                at=now_datetime(),
                                payload={
                                    "run_id": run.run_id if run else None,
                                    "reason": "pending_human_actions",
                                },
                            ),
                        )
                        await self.store.persist_workflow_run_async(event_id, record)
                        await self.ws.broadcast(
                            event_id, "event.updated", api_dict(self.store._to_summary(record))
                        )
                        await self.projection.broadcast_pending_actions(event_id)
                        return
                    if run and run.status == "pending" and run.paused_node_id:
                        await self.store.persist_workflow_run_async(event_id, record)
                        await self.ws.broadcast(
                            event_id, "event.updated", api_dict(self.store._to_summary(record))
                        )
                        self.schedule_workflow(event_id, run.run_id)
                        return
                    final_node_id = run.current_node_id if run else None
                    final_assessment = await self.risk_monitor.assess(
                        record,
                        stage="final_review",
                        target={"kind": "workflow", "runId": run.run_id if run else None},
                        context={
                            "workflowStatus": "ready_for_summary",
                            "nodeResults": {
                                key: value.model_dump(exclude={"rawText"})
                                for key, value in (run.node_results if run else {}).items()
                            },
                            "files": self._risk_file_summaries(record),
                        },
                        node_id=final_node_id,
                    )
                    if final_assessment is not None and final_assessment.shouldBlock:
                        if run:
                            run.status = "paused"
                            run.paused_node_id = final_node_id
                        await self.store.persist_workflow_run_async(event_id, record)
                        await self.ws.broadcast(
                            event_id, "event.updated", api_dict(self.store._to_summary(record))
                        )
                        await self.projection.broadcast_pending_actions(event_id)
                        return
                    if run:
                        run.status = "completed"
                        run.current_node_id = None
                        run.paused_node_id = None
                        run.ended_at = now_datetime()
                    await self.store.append_audit_entry_async(
                        event_id,
                        record,
                        AuditLogRecord(
                            action="workflow.completed",
                            at=now_datetime(),
                            payload={"run_id": run.run_id if run else None},
                        ),
                    )
                    if record.lifecycle == EventLifecycle.EXECUTING:
                        record.lifecycle = EventStateMachine.transition(
                            record.lifecycle, "workflow_done"
                        )
                    touch_event_activity(record)
                    await self.store.persist_workflow_milestone_async(event_id, record)
                await self.projection.workflow_completed(event_id)
                await HumanConfirmationService().send_automatically(
                    event_id,
                    workflow_run_id=run.run_id if run else None,
                )
            except (WorkflowCancelledError, asyncio.CancelledError):
                raise
            except Exception as exc:
                logger.exception("execute_workflow failed: %s", exc)
                async with self.store.get_lock(event_id):
                    record = await self.store.require_async(event_id)
                    run = self._resolve_run(record, run_id)
                    if run:
                        run.status = "failed"
                        run.error = str(exc)
                        run.ended_at = now_datetime()
                    await self.store.append_audit_entry_async(
                        event_id,
                        record,
                        AuditLogRecord(
                            action="workflow.failed",
                            at=now_datetime(),
                            payload={"run_id": run.run_id if run else None, "error": str(exc)},
                        ),
                    )
                    await self.risk_monitor.assess(
                        record,
                        stage="workflow_exception",
                        target={"kind": "workflow_error", "runId": run.run_id if run else None},
                        context={"error": str(exc), "state": self._state_snapshot(record)},
                        node_id=run.current_node_id if run else None,
                    )
                    await self.store.persist_workflow_milestone_async(event_id, record)
                await self.projection.workflow_failed(event_id, str(exc))
            finally:
                self.store.clear_task_record(event_id)

    def _resolve_run(self, record: EventRecord, run_id: str | None):
        if run_id is None:
            return record.workflow_runs[-1] if record.workflow_runs else None
        return next((run for run in record.workflow_runs if run.run_id == run_id), None)

    async def _assess_planning(self, record: EventRecord, event_id: str):
        if record.workflow_spec is None:
            return None
        return await self.risk_monitor.assess(
            record,
            stage="planning_review",
            target={"kind": "workflow_spec", "workflowId": record.workflow_id},
            context={
                "workflowSpec": record.workflow_spec.model_dump(),
                "files": self._risk_file_summaries(record),
            },
            node_id="manager",
        )
