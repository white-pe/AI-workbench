from __future__ import annotations

from uuid import uuid4

from linli_workbench.domain.agent_protocol import (
    ManagerClarification,
    ManagerPlan,
    message_body_for_card_display,
)
from linli_workbench.domain.agent_stream import AgentStreamEvent
from linli_workbench.domain.agent_turn import AgentTurnContext
from linli_workbench.domain.state_machine import EventLifecycle, EventStateMachine
from linli_workbench.domain.workflow_graph_projection import build_workflow_edges
from linli_workbench.domain.workflow_spec import AuditLogRecord, WorkflowSpecRecord
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import MessageAgent, WorkflowStep


class PlanningCommonMixin:
    @staticmethod
    def _is_customs_manager(manager) -> bool:
        return (
            manager.id in {"manager_customs", "mo4Fas"}
            or manager.qwenpaw_agent_id == "mo4Fas"
            or manager.name == "报关协同经理"
        )

    def _supersede_draft_specs(self, record: EventRecord) -> None:
        for item in record.workflow_specs:
            if item.status == "draft":
                item.status = "superseded"
        record.workflow_spec = None
        record.planning_message_id = None

    def _persist_manager_plan(
        self,
        record: EventRecord,
        event_id: str,
        manager,
        plan: ManagerPlan,
        valid: bool,
        *,
        agent_message_id: str,
    ) -> None:
        spec = plan.workflowSpec
        record.workflow_spec = spec
        workflow_id = record.workflow_id or f"wf-{event_id}-{uuid4().hex[:8]}"
        version = max((item.version for item in record.workflow_specs), default=0) + 1
        for item in record.workflow_specs:
            if item.status == "draft":
                item.status = "superseded"
        record.workflow_id = workflow_id
        record.workflow_specs.append(
            WorkflowSpecRecord(
                workflow_id=workflow_id,
                version=version,
                status="draft",
                spec=spec,
                parent_version=version - 1 or None,
            )
        )
        record.planning_message_id = agent_message_id
        record.workflow = self.projection.preview_steps(record, spec)
        record.workflow_edges = build_workflow_edges(spec)
        record.lifecycle = EventStateMachine.transition(record.lifecycle, "planning_ready")
        self.store.sync_summary(record)

    async def _persist_manager_clarification_locked(
        self,
        record: EventRecord,
        event_id: str,
        manager,
        clarification: ManagerClarification,
        *,
        message_id: str,
    ) -> None:
        self._supersede_draft_specs(record)
        record.workflow = [
            WorkflowStep(
                id="w0",
                time="—",
                title="等待编排",
                desc="请补充任务说明后，Manager 将生成规划。",
                role=manager.name,
                state="pending",
                nodeId="manager",
                statusLabel="待补充说明",
            )
        ]
        record.workflow_edges = []

        if record.lifecycle == EventLifecycle.AWAITING_CONFIRMATION:
            record.lifecycle = EventLifecycle.ESTABLISHING

        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action="manager.clarification_requested",
                at=now_datetime(),
                actor="manager",
                payload={"message_id": message_id},
            ),
        )
        self.store.sync_summary(record)

    async def _planning_failed_locked(
        self,
        record: EventRecord,
        event_id: str,
        manager,
        reason: str,
    ) -> None:
        record.planning_error = reason
        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action="workflow.draft_failed",
                at=now_datetime(),
                actor="manager",
                payload={"reason": reason},
            ),
        )
        self.store.sync_summary(record)
        await self.store.persist_lifecycle_async(event_id, record)
        await self._push_all(record)

    async def _manager_message_display_body(
        self,
        event_id: str,
        message_id: str,
        raw_text: str,
        parsed: ManagerPlan | ManagerClarification | None,
    ) -> str:
        if isinstance(parsed, ManagerClarification):
            return message_body_for_card_display(
                parsed.clarificationText or raw_text,
                parsed,
                allow_summary_fallback=True,
            )
        if isinstance(parsed, ManagerPlan):
            return message_body_for_card_display(
                parsed.planningText or raw_text,
                parsed,
                allow_summary_fallback=True,
            )

        record = await self.store.require_async(event_id)
        message = next(
            (m for m in record.messages if isinstance(m, MessageAgent) and m.id == message_id),
            None,
        )
        stream_raw = ""
        if message is not None:
            text_parts = [p for p in message.streamParts if p.type == "text" and p.content]
            if text_parts:
                stream_raw = text_parts[-1].content or ""
        return message_body_for_card_display(
            stream_raw or raw_text,
            parsed,
            allow_summary_fallback=True,
        )

    async def _deliver_manager_clarification(
        self,
        *,
        event_id: str,
        record: EventRecord,
        manager,
        turn: AgentTurnContext,
        clarification: ManagerClarification,
        thought_delta: str = "任务描述较简略，正在整理需补充的信息。",
    ) -> None:
        await self._run_agent_turn_with_events(
            event_id,
            turn,
            [
                AgentStreamEvent(
                    type="thought",
                    delta=thought_delta,
                    status="running",
                ),
                AgentStreamEvent(
                    type="text",
                    delta=clarification.clarificationText,
                    status="done",
                ),
            ],
            final_summary=clarification.clarificationText,
        )
        display_body = await self._manager_message_display_body(
            event_id,
            turn.message_id,
            clarification.clarificationText,
            clarification,
        )
        await self.projection.stream_completed(
            event_id,
            message_id=turn.message_id,
            final_summary=clarification.clarificationText,
            display_text=display_body,
            protocol_payload=clarification.model_dump(),
            protocol_parse_status="parsed",
        )
        await self._persist_manager_clarification_locked(
            record,
            event_id,
            manager,
            clarification,
            message_id=turn.message_id,
        )
        await self._push_all(record)
        await self.store.persist_manager_clarification_async(event_id, record)
