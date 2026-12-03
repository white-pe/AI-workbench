from __future__ import annotations

import asyncio

from linli_workbench.core.exceptions import AppError
from linli_workbench.domain.message_routing import collect_user_task_context
from linli_workbench.domain.state_machine import EventLifecycle, EventStateMachine
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.memory_store import now_datetime, touch_event_activity
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.observability.tracing import trace_span
from linli_workbench.services.agent_catalog_service import AgentCatalogService
from linli_workbench.services.manager_catalog_service import ManagerCatalogService
from linli_workbench.services.orchestration.planning_common import PlanningCommonMixin
from linli_workbench.services.orchestration.planning_manager_driven import (
    ManagerDrivenPlanningMixin,
)


class PlanningMixin(PlanningCommonMixin, ManagerDrivenPlanningMixin):
    _deferred_workflow_run_id: str | None = None

    async def generate_planning(self, event_id: str, user_text: str) -> None:
        deferred_run_id: str | None = None
        async with trace_span("manager.planning", eventId=event_id, nodeId="manager"):
            try:
                self.store.clear_task_record(event_id)
                self._deferred_workflow_run_id = None
                async with self.store.get_lock(event_id):
                    record = await self.store.require_async(event_id)
                    self.store.bind_task_record(event_id, record)
                    await self._generate_planning_locked(record, event_id, user_text)
                    deferred_run_id = self._deferred_workflow_run_id
                    self._deferred_workflow_run_id = None
            finally:
                self.store.clear_task_record(event_id)
        if deferred_run_id:
            record = await self.store.require_async(event_id)
            await self.ws.broadcast(
                event_id, "event.updated", api_dict(self.store._to_summary(record))
            )
            self.schedule_workflow(event_id, deferred_run_id)

    async def _generate_planning_locked(
        self,
        record: EventRecord,
        event_id: str,
        user_text: str,
    ) -> None:
        record.planning_error = None
        try:
            if record.lifecycle == EventLifecycle.DRAFT:
                record.lifecycle = EventStateMachine.transition(record.lifecycle, "user_message")

            await asyncio.sleep(1.2)
            await self._raise_if_cancelled(event_id)

            record = await self.store.require_async(event_id)
            latest_text, _ = collect_user_task_context(record)
            task_text = latest_text or user_text
            task_assessment = await self.risk_monitor.assess(
                record,
                stage="task_submission",
                target={"kind": "user_task"},
                context={
                    "taskText": task_text,
                    "files": self._risk_file_summaries(record),
                },
                node_id="manager",
            )
            if task_assessment is not None and task_assessment.shouldBlock:
                await self.store.append_audit_entry_async(
                    event_id,
                    record,
                    AuditLogRecord(
                        action="workflow.planning_blocked_by_risk",
                        at=now_datetime(),
                        payload={"assessment_id": task_assessment.id},
                    ),
                )
                touch_event_activity(record)
                self.store.sync_summary(record)
                await self.store.persist_planning_blocked_async(event_id, record)
                await self.ws.broadcast(
                    event_id, "event.updated", api_dict(self.store._to_summary(record))
                )
                return

            manager = ManagerCatalogService().resolve_for_event(record.manager_id)
            if not (manager.qwenpaw_agent_id or manager.id or "").strip():
                raise AppError(
                    "该 Manager 未配置 CoPaw Agent（qwenpawAgentId），无法生成规划",
                    status_code=422,
                )
            catalog = AgentCatalogService()
            selected_agents = [
                a
                for aid in record.candidate_agent_ids
                if (a := catalog.get_by_id(aid)) is not None
            ]
            await self._generate_manager_driven_planning_locked(
                record,
                event_id,
                task_text,
                manager,
                selected_agents,
            )
        except Exception:
            raise
