from __future__ import annotations

import asyncio
from uuid import uuid4

from linli_workbench.core.exceptions import ConflictError, NotFoundError
from linli_workbench.domain.state_machine import EventLifecycle, EventStateMachine
from linli_workbench.domain.workflow_spec import AuditLogRecord, WorkflowRunRecord, WorkflowSpec, WorkflowSpecRecord
from linli_workbench.domain.workflow_validator import WorkflowSpecValidator, WorkflowValidationResult
from linli_workbench.persistence.memory_store import get_store, now_datetime, touch_event_activity
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.schemas.workbench import EventSummary
from linli_workbench.schemas.workflow import WorkflowPreview, WorkflowStartResponse
from linli_workbench.services.event_access import require_visible_core_async
from linli_workbench.services.orchestration_service import OrchestrationService
from linli_workbench.services.workflow_projection_service import WorkflowProjectionService
from linli_workbench.services.risk_monitor_service import RiskMonitorService


class WorkflowService:
    def __init__(self) -> None:
        self.store = get_store()
        self.ws = get_ws_manager()
        self.orchestration = OrchestrationService()
        self.validator = WorkflowSpecValidator()
        self.projection = WorkflowProjectionService()
        self.risk_monitor = RiskMonitorService()

    async def create_draft(self, event_id: str, spec: WorkflowSpec) -> WorkflowPreview:
        await require_visible_core_async(event_id, store=self.store)
        async with self.store.get_lock(event_id):
            record = self.store.require(event_id)
            workflow_id = record.workflow_id or f"wf-{event_id}-{uuid4().hex[:8]}"
            version = max((item.version for item in record.workflow_specs), default=0) + 1
            validation = await self.validator.validate_async(spec, record)

            for item in record.workflow_specs:
                if item.status == "draft":
                    item.status = "superseded"
            item = WorkflowSpecRecord(
                workflow_id=workflow_id,
                version=version,
                status="draft",
                spec=spec,
                parent_version=version - 1 or None,
            )
            record.workflow_id = workflow_id
            record.workflow_spec = spec
            record.workflow_specs.append(item)
            if validation.valid and record.lifecycle in (EventLifecycle.DRAFT, EventLifecycle.ESTABLISHING):
                if record.lifecycle == EventLifecycle.DRAFT:
                    record.lifecycle = EventStateMachine.transition(record.lifecycle, "user_message")
                record.lifecycle = EventStateMachine.transition(record.lifecycle, "planning_ready")
                self.store.sync_summary(record)
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="workflow.draft_created",
                    at=now_datetime(),
                    payload={"workflow_id": workflow_id, "version": version, "valid": validation.valid},
                ),
            )
            await self.projection.publish_preview(event_id, record, spec)
            await self.risk_monitor.assess(
                record,
                stage="planning_review",
                target={"kind": "workflow_spec", "workflowId": workflow_id, "version": version},
                context={"workflowSpec": spec.model_dump()},
                node_id="manager",
            )
            await self.store.persist_workflow_draft_review_async(event_id, record)
            await self.ws.broadcast(event_id, "event.updated", api_dict(self.store._to_summary(record)))
            return self._preview(record.workflow_id, version, item.status, spec, validation, event_id)

    async def update_draft(self, workflow_id: str, spec: WorkflowSpec) -> WorkflowPreview:
        event_id = await self._event_id_for_workflow_async(workflow_id)
        return await self.create_draft(event_id, spec)

    def validate_for_event(self, event_id: str, spec: WorkflowSpec) -> WorkflowValidationResult:
        from linli_workbench.persistence.db.sync_bridge import run_async

        record = run_async(require_visible_core_async(event_id, store=self.store))
        return run_async(self.validator.validate_async(spec, record))

    def get_preview(self, workflow_id: str) -> WorkflowPreview:
        from linli_workbench.persistence.db.sync_bridge import run_async

        event_id = self._event_id_for_workflow(workflow_id)
        record = run_async(require_visible_core_async(event_id, store=self.store))
        item = self._latest_spec(record, workflow_id)
        validation = run_async(self.validator.validate_async(item.spec, record))
        return self._preview(workflow_id, item.version, item.status, item.spec, validation, event_id)

    async def _start_workflow_locked(
        self,
        event_id: str,
        record,
        workflow_id: str,
    ) -> WorkflowRunRecord | None:
        if record.workflow_runs and record.workflow_runs[-1].status in (
            "pending",
            "running",
            "paused",
        ):
            return record.workflow_runs[-1]

        if self.risk_monitor.has_unresolved_block(
            record, "task_submission", "planning_review"
        ):
            raise ConflictError("风险监控发现高风险项，完成处理前不能启动工作流")

        if record.lifecycle != EventLifecycle.AWAITING_CONFIRMATION:
            raise ConflictError("当前事件不处于待确认规划状态，不能启动工作流")

        item = self._latest_spec(record, workflow_id)
        validation = await self.validator.validate_async(item.spec, record)
        if not validation.valid:
            raise ConflictError("工作流校验未通过：" + "；".join(validation.errors))

        item.status = "frozen"
        record.workflow_spec = item.spec
        record.lifecycle = EventStateMachine.transition(record.lifecycle, "confirm")
        record.confirmed = True
        run = WorkflowRunRecord(
            run_id=f"run-{uuid4().hex[:8]}",
            workflow_id=workflow_id,
            thread_id=f"thread-{event_id}-{item.version}",
            spec_version=item.version,
            converter_pipeline=True,
            status="pending",
        )
        record.workflow_runs.append(run)
        touch_event_activity(record)
        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action="workflow.started",
                at=now_datetime(),
                payload={
                    "workflow_id": workflow_id,
                    "version": item.version,
                    "run_id": run.run_id,
                },
            ),
        )
        self.store.sync_summary(record)
        await self.store.persist_workflow_run_async(event_id, record)
        return run

    async def start_workflow(self, workflow_id: str) -> WorkflowStartResponse:
        event_id = await self._event_id_for_workflow_async(workflow_id)
        await require_visible_core_async(event_id, store=self.store)
        async with self.store.get_lock(event_id):
            record = self.store.require(event_id)
            run = await self._start_workflow_locked(event_id, record, workflow_id)

        await self.ws.broadcast(event_id, "event.updated", api_dict(self.store._to_summary(record)))
        self.orchestration.schedule_workflow(event_id, run.run_id)
        return WorkflowStartResponse(
            event=self.store._to_summary(record),
            workflowId=workflow_id,
            runId=run.run_id,
        )

    async def maybe_auto_confirm_planning(self, event_id: str, record) -> str | None:
        """Prepare workflow start after planning; caller schedules after planning task ends."""
        if not record.auto_proceed_enabled:
            return None
        if record.lifecycle != EventLifecycle.AWAITING_CONFIRMATION:
            return None
        if not record.workflow_id or record.workflow_spec is None:
            return None
        if self.risk_monitor.has_unresolved_block(
            record, "task_submission", "planning_review"
        ):
            return None

        item = self._latest_spec(record, record.workflow_id)
        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action="workflow.auto_proceeded",
                at=now_datetime(),
                payload={
                    "kind": "planning_confirm",
                    "workflowId": record.workflow_id,
                    "version": item.version,
                },
            ),
        )
        run = await self._start_workflow_locked(event_id, record, record.workflow_id)
        return run.run_id if run else None

    async def confirm_planning(self, event_id: str) -> EventSummary:
        await require_visible_core_async(event_id, store=self.store)
        record = self.store.require(event_id)

        if record.confirmed:
            self.store.sync_summary(record)
            return self.store._to_summary(record)

        if not record.workflow_id:
            if record.workflow_spec is None:
                raise ConflictError("事件尚未生成工作流草稿")
            record.workflow_id = f"wf-{event_id}-legacy"
            record.workflow_specs.append(
                WorkflowSpecRecord(
                    workflow_id=record.workflow_id,
                    version=1,
                    status="draft",
                    spec=record.workflow_spec,
                )
            )
            async with self.store.get_lock(event_id):
                await self.store.persist_workflow_specs_async(event_id, record)
        response = await self.start_workflow(record.workflow_id)
        return response.event

    def _event_id_for_workflow(self, workflow_id: str) -> str:
        event_id = self.store.repository.find_event_id_by_workflow_id(workflow_id)
        if event_id is not None:
            return event_id
        raise NotFoundError(f"工作流 {workflow_id} 不存在")

    async def _event_id_for_workflow_async(self, workflow_id: str) -> str:
        event_id = await self.store.repository.find_event_id_by_workflow_id_async(workflow_id)
        if event_id is not None:
            return event_id
        raise NotFoundError(f"工作流 {workflow_id} 不存在")

    def _latest_spec(self, record, workflow_id: str) -> WorkflowSpecRecord:
        candidates = [item for item in record.workflow_specs if item.workflow_id == workflow_id]
        if not candidates:
            if record.workflow_spec is None:
                raise NotFoundError(f"工作流 {workflow_id} 不存在")
            item = WorkflowSpecRecord(
                workflow_id=workflow_id,
                version=1,
                status="draft",
                spec=record.workflow_spec,
            )
            record.workflow_specs.append(item)
            return item
        return max(candidates, key=lambda item: item.version)

    def _preview(
        self,
        workflow_id: str,
        version: int,
        status: str,
        spec: WorkflowSpec,
        validation: WorkflowValidationResult,
        event_id: str,
    ) -> WorkflowPreview:
        record = self.store.require(event_id)
        return WorkflowPreview(
            workflowId=workflow_id,
            version=version,
            status=status,
            validation=validation,
            preview=self.projection.preview_steps(record, spec),
            spec=spec,
        )
