from __future__ import annotations

import asyncio

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import (
    get_current_user_display_name,
    get_current_user_id,
)
from linli_workbench.domain.message_routing import (
    collect_user_task_context,
    merge_mentions,
    resolve_user_message_route,
)
from linli_workbench.domain.state_machine import EventLifecycle, EventStateMachine
from linli_workbench.persistence.memory_store import get_store, now_datetime, touch_event_activity
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.schemas.workbench import (
    MessageMention,
    MessageUserText,
    UserMessageDelivery,
    UserMessageResponse,
)
from linli_workbench.services.event_access import require_visible_async
from linli_workbench.services.file_service import get_file_service
from linli_workbench.services.members_display import members_for_api
from linli_workbench.services.mention_targets import (
    apply_mention_states,
    validate_mentions_for_send,
)
from linli_workbench.services.notification.service import get_notification_service
from linli_workbench.services.orchestration_service import OrchestrationService


class MessageService:
    def __init__(self) -> None:
        self.store = get_store()
        self.settings = get_settings()
        self.ws = get_ws_manager()
        self.orchestration = OrchestrationService()

    async def send_user_message(
        self,
        event_id: str,
        text: str,
        *,
        mentions: list[MessageMention] | None = None,
        file_ids: list[str] | None = None,
    ) -> UserMessageResponse:
        trimmed = text.strip()
        requested_file_ids = list(file_ids or [])

        async with self.store.get_lock(event_id):
            record = await require_visible_async(event_id, store=self.store)
            display_members = await members_for_api(record)
            members_with_states = apply_mention_states(
                display_members,
                record,
                current_user_id=get_current_user_id(),
            )
            merged_mentions = merge_mentions(
                text=trimmed,
                members=members_with_states,
                record=record,
                explicit=mentions or [],
            )
            validate_mentions_for_send(merged_mentions, members_with_states)
            resolved = resolve_user_message_route(record, merged_mentions)

            committed_file_ids: list[str] = []
            if requested_file_ids:
                committed = await get_file_service().commit_staged(event_id, requested_file_ids)
                committed_file_ids = [item.id for item in committed]
                existing_ids = {f.id for f in record.files}
                for item in committed:
                    if item.id not in existing_ids:
                        record.files.append(item)

            if not trimmed and not committed_file_ids:
                raise AppError("消息内容与附件不能同时为空", status_code=422)

            msg = MessageUserText(
                id=f"msg-user-{event_id}-{int(asyncio.get_event_loop().time() * 1000)}",
                at=now_datetime(),
                author=await self._resolve_current_user_author(),
                authorRole=self.settings.demo_user_role,
                text=trimmed,
                mentions=merged_mentions,
                fileIds=committed_file_ids,
            )
            record.messages.append(msg)
            touch_event_activity(record)
            self.store.sync_summary(record)
            await self.store.persist_message_async(event_id, record, msg)
            await self.ws.broadcast(event_id, "message.created", msg.model_dump())
            summary = self.store._to_summary(record)
            await self.ws.broadcast(event_id, "event.updated", api_dict(summary))

            if merged_mentions:
                await get_notification_service().notify_message_mentions(
                    event_id,
                    record,
                    message_text=trimmed or "（附件）",
                    mentions=merged_mentions,
                    sender_user_id=get_current_user_id(),
                )

            if resolved.route == "human_only":
                delivery = UserMessageDelivery(
                    mode="plain",
                    status="saved",
                    message="已通知被 @ 的协作者。",
                )
            elif resolved.route == "manager_planning":
                if record.lifecycle == EventLifecycle.DRAFT:
                    record.lifecycle = EventStateMachine.transition(record.lifecycle, "user_message")
                    self.store.sync_summary(record)
                    await self.store.persist_lifecycle_async(event_id, record)
                elif record.lifecycle == EventLifecycle.AWAITING_CONFIRMATION:
                    record.lifecycle = EventStateMachine.transition(record.lifecycle, "user_message")
                    self.store.sync_summary(record)
                    await self.store.persist_lifecycle_async(event_id, record)

                latest_text, _ = collect_user_task_context(record)
                self.store.clear_task_record(event_id)
                self.orchestration.schedule_planning(event_id, latest_text or trimmed)

                user_turn_count = sum(1 for m in record.messages if isinstance(m, MessageUserText))
                had_prior_plan = bool(record.workflow_specs or record.planning_message_id)
                planning_message = (
                    "已发送给 Manager 修订规划。"
                    if had_prior_plan and user_turn_count > 1
                    else "已发送给 Manager 生成规划。"
                )
                if resolved.ignored_mentions:
                    planning_message += "（流程开始前由 Manager 统一处理，已忽略对业务 Agent 的 @ 提及。）"

                delivery = UserMessageDelivery(
                    mode="planning_revision" if had_prior_plan else "planning",
                    status="scheduled",
                    targetNodeId="manager",
                    targetKind="manager",
                    ignoredMentions=resolved.ignored_mentions,
                    message=planning_message,
                )
            elif resolved.route == "workflow_default":
                delivery = await self.orchestration.route_user_message_to_workflow(
                    event_id,
                    message_id=msg.id,
                    user_text=msg.text or "（附件）",
                )
            elif resolved.route == "direct_agent":
                delivery = UserMessageDelivery(
                    mode="direct_agent",
                    status="saved",
                    targetKind="agent",
                    targetAgentId=resolved.primary.target_id if resolved.primary else None,
                    targetAgentName=resolved.primary.display_name if resolved.primary else None,
                    message="暂不支持跨节点直聊，请在当前暂停节点对话或等待流程推进。",
                )
            else:
                hint = "执行中请联系当前节点智能体，或等待 Manager 总结。"
                if resolved.primary and resolved.primary.target_kind == "manager":
                    hint = "执行中暂不支持单独 @Manager，请通过当前节点或等待 Manager 总结。"
                delivery = UserMessageDelivery(
                    mode="plain",
                    status="saved",
                    targetKind=resolved.primary.target_kind if resolved.primary else None,
                    message=hint,
                )

            return UserMessageResponse(message=msg, delivery=delivery)

    async def _resolve_current_user_author(self) -> str:
        display_name = get_current_user_display_name()
        if display_name:
            return display_name

        user_id = get_current_user_id()
        if user_id is not None and self.settings.database_url:
            try:
                factory = get_async_session_factory()
                async with factory() as session:
                    row = await session.get(m.SysUserRow, user_id)
                if row is not None:
                    name = (row.nick_name or row.user_name or "").strip()
                    if name:
                        return name[:64]
            except Exception:
                pass

        return self.settings.demo_user_name
