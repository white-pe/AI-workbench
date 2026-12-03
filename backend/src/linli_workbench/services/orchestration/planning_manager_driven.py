from __future__ import annotations

from linli_workbench.domain.agent_protocol import ManagerClarification, ManagerPlan
from linli_workbench.services.protocol_retry import manager_parse_outcome
from linli_workbench.domain.agent_turn import AgentTurnContext, new_agent_turn_message_id
from linli_workbench.domain.workflow_spec import AgentSessionRecord, AuditLogRecord
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.services.file_service import get_file_service
from linli_workbench.services.session_keys import (
    build_planning_session_id,
    planning_session_key,
    resolve_agent_session,
)


class ManagerDrivenPlanningMixin:
    async def _generate_manager_driven_planning_locked(
        self,
        record: EventRecord,
        event_id: str,
        user_text: str,
        manager,
        selected_agents: list,
    ) -> None:
        manager_agent_id = manager.qwenpaw_agent_id or manager.id
        session = resolve_agent_session(
            record,
            planning_session_key(),
            agent_id=manager_agent_id,
            session_id=build_planning_session_id(event_id),
            user_id=self._current_user_key(),
            channel=self.settings.qwenpaw_default_channel,
        )

        record = await self.store.require_async(event_id)
        await get_file_service().ensure_download_urls_for_event_async(event_id)
        record = await self.store.require_async(event_id)
        manager_memories: list[dict] = []
        try:
            from linli_workbench.services.agent_memory_service import AgentMemoryService

            manager_memories = await AgentMemoryService().manager_memories_for_task(
                manager_agent_id=manager_agent_id,
                task_text=user_text,
            )
        except Exception as exc:
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="manager.memory_lookup_failed",
                    at=now_datetime(),
                    actor="manager",
                    payload={"error": str(exc)[:500]},
                ),
            )
        if manager_memories:
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="manager.memory_matched",
                    at=now_datetime(),
                    actor="manager",
                    payload={
                        "managerAgentId": manager_agent_id,
                        "memoryIds": [
                            item.get("memoryId") for item in manager_memories if item.get("memoryId")
                        ],
                        "similarities": [
                            item.get("similarity")
                            for item in manager_memories
                            if item.get("similarity") is not None
                        ],
                        "scores": [
                            item.get("score")
                            for item in manager_memories
                            if item.get("score") is not None
                        ],
                        "qualityScores": [
                            item.get("qualityScore")
                            for item in manager_memories
                            if item.get("qualityScore") is not None
                        ],
                    },
                ),
            )
        prompt = self._manager_prompt(
            record,
            event_id,
            user_text,
            manager,
            selected_agents,
            session=session,
            manager_memories=manager_memories,
        )
        message_id = new_agent_turn_message_id(event_id)
        turn = AgentTurnContext(
            message_id=message_id,
            actor_name=manager.name,
            actor_role=manager.role,
            actor_type="manager",
            agent_id=manager_agent_id,
            node_id="manager",
            workflow_node_id=None,
            initial_summary="Manager 正在生成规划…",
        )
        raw_plan = await self._run_manager_planning_turn(
            event_id,
            turn,
            task_text=prompt,
            session=session,
        )

        await self._finalize_manager_plan_locked(
            event_id,
            record,
            manager,
            turn,
            prompt,
            session,
            raw_plan,
        )

    async def _finalize_manager_plan_locked(
        self,
        event_id: str,
        record: EventRecord,
        manager,
        turn: AgentTurnContext,
        prompt: str,
        session: AgentSessionRecord,
        raw_plan: str,
    ) -> None:
        parsed, parse_error = manager_parse_outcome(raw_plan)
        if isinstance(parsed, ManagerClarification):
            display_body = await self._manager_message_display_body(
                event_id, turn.message_id, raw_plan, parsed
            )
            await self.projection.stream_completed(
                event_id,
                message_id=turn.message_id,
                final_summary=parsed.clarificationText,
                display_text=display_body,
                protocol_payload=parsed.model_dump(),
                protocol_parse_status="parsed",
            )
            await self._persist_manager_clarification_locked(
                record,
                event_id,
                manager,
                parsed,
                message_id=turn.message_id,
            )
            await self._push_all(record)
            await self.store.persist_manager_clarification_async(event_id, record)
            return

        plan = parsed if isinstance(parsed, ManagerPlan) else None
        if plan is None:
            detail = f"Manager 未返回合法规划：{parse_error}"
            await self.projection.stream_completed(
                event_id,
                message_id=turn.message_id,
                final_summary=detail,
                failed=True,
            )
            await self._planning_failed_locked(record, event_id, manager, detail)
            return

        display_body = await self._manager_message_display_body(
            event_id, turn.message_id, raw_plan, plan
        )
        await self.projection.stream_completed(
            event_id,
            message_id=turn.message_id,
            final_summary=plan.planningText or "已完成任务理解与意图链编排。",
            display_text=display_body,
            protocol_payload=plan.model_dump(),
            protocol_parse_status="parsed",
        )

        workflow_spec = plan.workflowSpec.model_copy(update={"event_id": event_id})
        plan = plan.model_copy(update={"workflowSpec": workflow_spec})
        validation = await self.validator.validate_async(workflow_spec, record)
        if not validation.valid:
            validation_detail = "Manager 规划校验未通过：" + "；".join(validation.errors)
            await self.projection.stream_completed(
                event_id,
                message_id=turn.message_id,
                final_summary=validation_detail,
                failed=True,
            )
            await self._planning_failed_locked(
                record,
                event_id,
                manager,
                validation_detail,
            )
            return

        self._persist_manager_plan(
            record,
            event_id,
            manager,
            plan,
            validation.valid,
            agent_message_id=turn.message_id,
        )
        workflow_id = record.workflow_id or ""
        version = record.workflow_specs[-1].version if record.workflow_specs else 0
        await self.store.append_audit_entry_async(
            event_id,
            record,
            AuditLogRecord(
                action="workflow.draft_created",
                at=now_datetime(),
                actor="manager",
                payload={
                    "workflow_id": workflow_id,
                    "version": version,
                    "valid": validation.valid,
                },
            ),
        )
        await self._assess_planning(record, event_id)
        await self._push_all(record)
        await self.store.persist_manager_plan_async(event_id, record)
        from linli_workbench.services.workflow_service import WorkflowService

        deferred_run_id = await WorkflowService().maybe_auto_confirm_planning(event_id, record)
        if deferred_run_id:
            self._deferred_workflow_run_id = deferred_run_id
