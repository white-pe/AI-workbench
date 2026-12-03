from __future__ import annotations

from uuid import uuid4

from linli_workbench.core.exceptions import AppError, ConflictError
from linli_workbench.domain.workflow_spec import AuditLogRecord, UserGuidanceRecord, WorkflowNode
from linli_workbench.persistence.memory_store import now_datetime, touch_event_activity
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.schemas.workbench import (
    HumanActionResolveRequest,
    HumanActionResolveResponse,
    MessageUserText,
    UserMessageDelivery,
)
from linli_workbench.domain.auto_proceed import find_confirm_choice
from linli_workbench.services.human_action_resolve import (
    resolution_question_kind_for_confirm,
    validate_resolve_payload,
)
from linli_workbench.core.config import get_settings
from linli_workbench.services.file_service import get_file_service


class HumanGuidanceMixin:
    _ARCHIVED_RUN_MESSAGE = "该任务为历史归档，无法继续执行"

    @staticmethod
    def _ensure_run_resumable(run) -> None:
        if not getattr(run, "converter_pipeline", False):
            raise ConflictError(HumanGuidanceMixin._ARCHIVED_RUN_MESSAGE)

    async def _auto_proceed_flow_gate_locked(
        self,
        event_id: str,
        record: EventRecord,
        run,
        node: WorkflowNode,
        action: dict,
    ) -> bool:
        """Resolve a flow_gate confirm without user interaction; defer workflow resume."""
        if run is None:
            return False
        choice = find_confirm_choice(
            action.get("questions"),
            source=str(action.get("source") or ""),
        )
        if choice is None:
            return False

        _, _, label = choice
        user_text = f"已自动确认：{label}"
        settings = get_settings()
        message_id = f"msg-user-{event_id}-{uuid4().hex[:8]}"
        resolved_at = now_datetime()

        msg = MessageUserText(
            id=message_id,
            at=resolved_at,
            author=settings.demo_user_name,
            authorRole=settings.demo_user_role,
            text=user_text,
            mentions=[],
            fileIds=[],
        )
        record.messages.append(msg)
        touch_event_activity(record)
        self.store.sync_summary(record)
        await self.store.persist_message_async(event_id, record, msg)
        await self.ws.broadcast(event_id, "message.created", msg.model_dump())

        action_id = action.get("id")
        action["resolved"] = True
        action["resolutionText"] = user_text
        action["resolvedAt"] = resolved_at
        record.pending_human_actions.append(action)
        await self.store.upsert_pending_actions_async(event_id, record, [action])

        guidance = UserGuidanceRecord(
            message_id=message_id,
            text=user_text,
            node_id=node.id,
            agent_id=node.agent_id,
            action_ids=[str(action_id)] if action_id else [],
            created_at=resolved_at,
            resolution_intent="confirm",
            resolution_question_kind="flow_gate",
            selected_choice_label=label,
        )
        run.node_user_guidance.setdefault(node.id, []).append(guidance)
        run.status = "pending"
        run.paused_node_id = node.id
        run.current_node_id = node.id
        run.resume_count += 1

        audit_entries = [
            AuditLogRecord(
                action="workflow.auto_proceeded",
                at=resolved_at,
                payload={
                    "kind": "agent_result_flow_gate",
                    "nodeId": node.id,
                    "actionId": action_id,
                },
            ),
            AuditLogRecord(
                action="workflow.user_guidance_delivered",
                at=resolved_at,
                actor="system",
                payload={
                    "run_id": run.run_id,
                    "node_id": node.id,
                    "message_id": message_id,
                    "action_ids": [action_id] if action_id else [],
                    "auto": True,
                },
            ),
            AuditLogRecord(
                action="workflow.node_resumed_with_guidance",
                at=resolved_at,
                payload={
                    "run_id": run.run_id,
                    "node_id": node.id,
                    "resolution_intent": "confirm",
                    "auto": True,
                },
            ),
        ]
        audit_entries.append(
            AuditLogRecord(
                action="workflow.node_resumed_converter_only",
                at=resolved_at,
                payload={"run_id": run.run_id, "node_id": node.id, "auto": True},
            )
        )
        await self.store.append_audit_entries_async(event_id, record, audit_entries)
        await self.store.persist_workflow_run_async(event_id, record)
        await self.ws.broadcast(event_id, "event.updated", api_dict(self.store._to_summary(record)))
        return True

    async def resolve_pending_human_action(
        self,
        event_id: str,
        action_id: str,
        body: HumanActionResolveRequest,
    ) -> HumanActionResolveResponse:
        async with self.store.get_lock(event_id):
            record = await self.store.require_async(event_id)
            action = next(
                (a for a in record.pending_human_actions if a.get("id") == action_id),
                None,
            )
            if action is None:
                raise AppError("待办不存在", status_code=404)
            if action.get("resolved"):
                raise AppError("该待办已处理", status_code=400)

            answer_payloads = [
                a.model_dump(by_alias=True) for a in body.answers
            ] if body.answers else None
            user_text, intent, structured_answers = validate_resolve_payload(
                action,
                resolution_intent=body.resolution_intent,
                question_index=body.question_index,
                choice_index=body.choice_index,
                label=body.label,
                detail_text=body.detail_text,
                answers=answer_payloads,
            )

            settings = get_settings()
            message_id = f"msg-user-{event_id}-{uuid4().hex[:8]}"

            committed_file_ids: list[str] = []
            if body.file_ids:
                committed = await get_file_service().commit_staged(event_id, body.file_ids)
                committed_file_ids = [item.id for item in committed]

            msg = MessageUserText(
                id=message_id,
                at=now_datetime(),
                author=settings.demo_user_name,
                authorRole=settings.demo_user_role,
                text=user_text,
                mentions=[],
                fileIds=committed_file_ids,
            )
            record.messages.append(msg)
            touch_event_activity(record)
            self.store.sync_summary(record)
            await self.store.persist_message_async(event_id, record, msg)
            await self.ws.broadcast(event_id, "message.created", msg.model_dump())

            run = self._resolve_run(record, None)
            if run is None:
                raise AppError("当前事件无工作流运行", status_code=400)
            self._ensure_run_resumable(run)

            paused_node_id = action.get("nodeId") or run.paused_node_id
            if not paused_node_id:
                raise AppError("无法定位暂停节点", status_code=400)

            delivery = await self._resume_current_node_with_guidance_locked(
                event_id,
                record,
                run,
                message_id=message_id,
                user_text=user_text,
                unresolved_actions=[action],
                resolution_intent=intent,
                resolution_question_kind=resolution_question_kind_for_confirm(
                    action,
                    question_index=body.question_index,
                )
                if intent == "confirm"
                else None,
                structured_answers=structured_answers,
                selected_choice_label=body.label,
                resolution_file_ids=committed_file_ids or body.file_ids,
            )
            return HumanActionResolveResponse(
                userMessageId=message_id,
                delivery=delivery,
            )

    async def route_user_message_to_workflow(
        self,
        event_id: str,
        *,
        message_id: str,
        user_text: str,
    ) -> UserMessageDelivery:
        async with self.store.get_lock(event_id):
            record = await self.store.require_async(event_id)
            run = self._resolve_run(record, None)
            if run is None:
                return UserMessageDelivery(
                    mode="plain",
                    status="saved",
                    message="消息已保存到对话中。",
                )

            unresolved_actions = self._unresolved_human_actions(record)
            if run.status == "paused" or unresolved_actions:
                self._ensure_run_resumable(run)
                return await self._resume_current_node_with_guidance_locked(
                    event_id,
                    record,
                    run,
                    message_id=message_id,
                    user_text=user_text,
                    unresolved_actions=unresolved_actions,
                )

            if run.status == "running" and run.current_node_id:
                node = self._node_by_id(record, run.current_node_id)
                guidance = UserGuidanceRecord(
                    message_id=message_id,
                    text=user_text,
                    node_id=run.current_node_id,
                    agent_id=node.agent_id if node else None,
                    created_at=now_datetime(),
                )
                run.queued_user_guidance.append(guidance)
                await self.store.append_audit_entry_async(
                    event_id,
                    record,
                    AuditLogRecord(
                        action="workflow.user_guidance_queued",
                        at=guidance.created_at,
                        actor="user",
                        payload={
                            "run_id": run.run_id,
                            "node_id": run.current_node_id,
                            "message_id": message_id,
                        },
                    ),
                )
                await self.store.persist_workflow_run_async(event_id, record)
                return UserMessageDelivery(
                    mode="queued",
                    status="queued",
                    targetNodeId=run.current_node_id,
                    targetAgentId=node.agent_id if node else None,
                    targetAgentName=node.agent_name if node else None,
                    message="当前节点正在执行，消息已保留为后续上下文。",
                )

            return UserMessageDelivery(
                mode="plain",
                status="saved",
                message="消息已保存到对话中。",
            )

    async def resume_workflow_after_user_input(self, event_id: str, user_text: str) -> bool:
        delivery = await self.route_user_message_to_workflow(
            event_id,
            message_id=f"legacy-{uuid4().hex[:8]}",
            user_text=user_text,
        )
        return delivery.mode == "agent_guidance"

    async def _resume_current_node_with_guidance_locked(
        self,
        event_id: str,
        record: EventRecord,
        run,
        *,
        message_id: str,
        user_text: str,
        unresolved_actions: list[dict],
        resolution_intent: str | None = None,
        resolution_question_kind: str | None = None,
        structured_answers: list[dict] | None = None,
        selected_choice_label: str | None = None,
        resolution_file_ids: list[str] | None = None,
    ) -> UserMessageDelivery:
        if run.status != "paused" and not unresolved_actions:
            return UserMessageDelivery(
                mode="plain",
                status="saved",
                message="消息已保存到对话中。",
            )

        self._ensure_run_resumable(run)

        paused_node_id = (
            run.paused_node_id
            or (unresolved_actions[-1].get("nodeId") if unresolved_actions else None)
        )
        if not paused_node_id:
            return UserMessageDelivery(
                mode="plain",
                status="saved",
                message="消息已保存到对话中。",
            )

        actions = [
            action
            for action in unresolved_actions
            if action.get("nodeId") == paused_node_id
        ]
        if not actions and unresolved_actions:
            return UserMessageDelivery(
                mode="plain",
                status="saved",
                message="消息已保存到对话中。",
            )

        resolved_at = now_datetime()
        action_ids = [str(action.get("id")) for action in actions if action.get("id")]
        for action in actions:
            action["resolved"] = True
            action["resolutionText"] = user_text
            action["resolvedAt"] = resolved_at
            if resolution_file_ids:
                action["resolutionFiles"] = list(resolution_file_ids)

        node = self._node_by_id(record, paused_node_id)
        if node and node.agent_id and any(
            action.get("source") == "protocol_parse_failed" for action in actions
        ):
            manager_agent_id, _, manager_err = self.manager_converter.resolve_manager_agent_id(
                record.manager_id
            )
            if manager_agent_id and not manager_err:
                rotated = self.rotate_node_execution_sessions(
                    record,
                    node,
                    event_id=event_id,
                    manager_agent_id=manager_agent_id,
                )
                await self.store.append_audit_entry_async(
                    event_id,
                    record,
                    AuditLogRecord(
                        action="agent.session_rotated",
                        at=now_datetime(),
                        actor="user",
                        payload={
                            "node_id": paused_node_id,
                            "rotated_keys": ["worker", "converter"],
                            "old_session_ids": rotated,
                            "reason": "user_retry_after_protocol_parse_failed",
                        },
                    ),
                )
            await self.store.persist_workflow_run_async(event_id, record)
        guidance = UserGuidanceRecord(
            message_id=message_id,
            text=user_text,
            node_id=paused_node_id,
            agent_id=node.agent_id if node else None,
            action_ids=action_ids,
            created_at=resolved_at,
            resolution_intent=resolution_intent,
            resolution_question_kind=resolution_question_kind,
            selected_choice_label=selected_choice_label,
            answers=structured_answers,
        )
        run.node_user_guidance.setdefault(paused_node_id, []).append(guidance)
        run.status = "pending"
        run.paused_node_id = paused_node_id
        run.resume_count += 1
        await self.store.upsert_pending_actions_async(event_id, record, actions)
        await self.store.append_audit_entries_async(
            event_id,
            record,
            [
                AuditLogRecord(
                    action="workflow.user_guidance_delivered",
                    at=resolved_at,
                    actor="user",
                    payload={
                        "run_id": run.run_id,
                        "node_id": paused_node_id,
                        "message_id": message_id,
                        "action_ids": action_ids,
                    },
                ),
                AuditLogRecord(
                    action="workflow.node_resumed_with_guidance",
                    at=resolved_at,
                    payload={
                        "run_id": run.run_id,
                        "node_id": paused_node_id,
                        "resolution_intent": resolution_intent,
                    },
                ),
                *(
                    [
                        AuditLogRecord(
                            action="workflow.node_resumed_converter_only",
                            at=resolved_at,
                            payload={"run_id": run.run_id, "node_id": paused_node_id},
                        )
                    ]
                    if resolution_intent == "confirm"
                    and resolution_question_kind == "flow_gate"
                    else []
                ),
            ],
        )
        await self.store.persist_workflow_run_async(event_id, record)

        await self.ws.broadcast(event_id, "event.updated", api_dict(self.store._to_summary(record)))
        await self.projection.broadcast_pending_actions(event_id)
        self.schedule_workflow(event_id, run.run_id)
        return UserMessageDelivery(
            mode="agent_guidance",
            status="delivered",
            targetNodeId=paused_node_id,
            targetAgentId=node.agent_id if node else None,
            targetAgentName=node.agent_name if node else None,
            message="已发送给当前暂停节点智能体。",
        )

    def _node_by_id(self, record: EventRecord, node_id: str | None) -> WorkflowNode | None:
        if node_id is None or record.workflow_spec is None:
            return None
        return next((node for node in record.workflow_spec.nodes if node.id == node_id), None)

    @staticmethod
    def _unresolved_human_actions(record: EventRecord) -> list[dict]:
        return [action for action in record.pending_human_actions if not action.get("resolved")]

    @staticmethod
    def _resolved_human_actions(record: EventRecord) -> list[dict]:
        return [action for action in record.pending_human_actions if action.get("resolved")]

    def _latest_user_resolution(self, record: EventRecord, node_id: str | None = None) -> dict | None:
        actions = self._resolved_human_actions(record)
        if node_id is not None:
            actions = [action for action in actions if action.get("nodeId") == node_id]
        return actions[-1] if actions else None

    def _node_user_guidance(self, record: EventRecord, node_id: str) -> list[dict]:
        run = self._resolve_run(record, None)
        if run is None:
            return []
        return [
            guidance.model_dump()
            for guidance in run.node_user_guidance.get(node_id, [])
            if guidance.consumed_at is None
        ]

    def _queued_user_guidance_for_node(self, record: EventRecord, node_id: str) -> list[dict]:
        run = self._resolve_run(record, None)
        if run is None:
            return []
        return [
            guidance.model_dump()
            for guidance in run.queued_user_guidance
            if guidance.consumed_at is None and guidance.node_id != node_id
        ]

    @staticmethod
    def _mark_node_guidance_consumed(run, node_id: str) -> None:
        consumed_at = now_datetime()
        for guidance in run.node_user_guidance.get(node_id, []):
            if guidance.consumed_at is None:
                guidance.consumed_at = consumed_at
        for guidance in run.queued_user_guidance:
            if guidance.consumed_at is None and guidance.node_id != node_id:
                guidance.consumed_at = consumed_at

