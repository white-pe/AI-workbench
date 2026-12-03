from __future__ import annotations

import asyncio
from datetime import datetime

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError, ConflictError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.domain.risk_monitoring import RiskMonitorMode
from linli_workbench.domain.state_machine import EventLifecycle, EventStateMachine, LIFECYCLE_LABELS
from linli_workbench.persistence.summary_helpers import build_event_summary
from linli_workbench.domain.workflow_spec import AuditLogRecord
from linli_workbench.persistence.memory_store import (
    MemoryStore,
    get_store,
    now_datetime,
    touch_event_activity,
)
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.domain.execution_state import unresolved_pending_human_actions
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.services.file_service import get_file_service
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.agent import AgentCatalogItem, ManagerCatalogItem
from linli_workbench.schemas.workbench import (
    EventDetail,
    EventDetailCore,
    EventGuideSubmitResponse,
    EventPatch,
    EventSummary,
    EventWorkflowFragment,
    Member,
    Message,
    WorkflowStep,
)
from linli_workbench.services.agent_catalog_service import AgentCatalogService
from linli_workbench.services.catalog_entitlement_service import CatalogEntitlementService
from linli_workbench.services.manager_catalog_service import ManagerCatalogService
from linli_workbench.services.event_access import require_event_owner, require_visible_core_async
from linli_workbench.services.risk_monitor_service import RiskMonitorService


def _members_from_catalog(
    manager: ManagerCatalogItem,
    agents: list[AgentCatalogItem],
) -> list[Member]:
    return [
        Member(
            id=f"m-{manager.id}",
            name=manager.name,
            role="Manager",
            tag=manager.tag,
            online=manager.status in ("running", "online"),
        ),
        *[
            Member(
                id=f"m-{a.id}",
                name=a.name,
                role="Agent",
                tag=a.tag,
                online=a.status in ("running", "online"),
            )
            for a in agents
        ],
    ]


class EventService:
    def __init__(self, store: MemoryStore | None = None) -> None:
        self.store = store or get_store()
        self.ws = get_ws_manager()

    def list_events(self) -> list[EventSummary]:
        from linli_workbench.persistence.memory_store import resolve_updated_at
        from linli_workbench.services.event_folder_service import EventFolderService

        user_id = get_current_user_id()
        items = self.store.list_summaries(viewer_user_id=user_id)

        folder_map: dict[str, str] = {}
        if user_id is not None and items:
            folder_map = run_async(
                EventFolderService().folder_ids_for_events(user_id, [e.id for e in items])
            )
        if folder_map:
            items = [e.model_copy(update={"folder_id": folder_map.get(e.id)}) for e in items]

        def sort_key(s: EventSummary) -> str:
            return resolve_updated_at(s)

        in_progress = sorted(
            [e for e in items if e.lifecycle != EventLifecycle.COMPLETED.value],
            key=sort_key,
            reverse=True,
        )
        completed = sorted(
            [e for e in items if e.lifecycle == EventLifecycle.COMPLETED.value],
            key=sort_key,
            reverse=True,
        )
        return in_progress + completed

    def get_detail(self, event_id: str) -> EventDetail:
        return self.store.to_detail(self.store.require(event_id))

    async def get_detail_core(self, event_id: str) -> EventDetailCore:
        record = await require_visible_core_async(event_id, store=self.store)
        return await self._to_detail_core_with_display_members(record)

    async def get_detail_legacy(self, event_id: str) -> EventDetail:
        from linli_workbench.services.event_access import require_visible_async
        from linli_workbench.services.members_display import members_for_api

        from linli_workbench.core.request_context import get_current_user_id
        from linli_workbench.services.mention_targets import apply_mention_states

        record = await require_visible_async(event_id, store=self.store)
        detail = self.store.to_detail(record)
        display_members = await members_for_api(record)
        detail.members = apply_mention_states(
            display_members,
            record,
            current_user_id=get_current_user_id(),
        )
        return detail

    async def _to_detail_core_with_display_members(self, record: EventRecord) -> EventDetailCore:
        from linli_workbench.core.request_context import get_current_user_id
        from linli_workbench.services.members_display import members_for_api
        from linli_workbench.services.mention_targets import apply_mention_states

        core = self.store.to_detail_core(record)
        display_members = await members_for_api(record)
        core.members = apply_mention_states(
            display_members,
            record,
            current_user_id=get_current_user_id(),
        )
        return core

    async def get_messages(self, event_id: str) -> list[Message]:
        await require_visible_core_async(event_id, store=self.store)
        from linli_workbench.persistence.event_serialization import messages_for_api

        messages = await self.store._repo().load_messages_async(event_id)
        return messages_for_api(messages)

    async def get_workflow(self, event_id: str) -> EventWorkflowFragment:
        await require_visible_core_async(event_id, store=self.store)
        steps, edges = await self.store._repo().load_workflow_async(event_id)
        return EventWorkflowFragment(workflow=steps, workflowEdges=edges)

    def get_summary(self, event_id: str) -> EventSummary:
        record = self.store.require(event_id)
        self.store.sync_summary(record)
        return self.store._to_summary(record)

    def _purge_orphan_guide_drafts(self, *, exclude_event_id: str | None = None) -> None:
        if self.store.repository is None:
            return
        for event_id in self.store.repository.list_orphan_guide_draft_ids():
            if event_id == exclude_event_id:
                continue
            try:
                self.delete_event(event_id)
            except Exception:
                pass

    def _schedule_purge_orphan_guide_drafts(self, *, exclude_event_id: str) -> None:
        async def _run() -> None:
            await self._purge_orphan_guide_drafts_async(exclude_event_id=exclude_event_id)

        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_run())
        except RuntimeError:
            self._purge_orphan_guide_drafts(exclude_event_id=exclude_event_id)

    async def _purge_orphan_guide_drafts_async(self, *, exclude_event_id: str) -> None:
        if self.store.repository is None:
            return
        list_async = getattr(self.store.repository, "list_orphan_guide_draft_ids_async", None)
        if list_async is None:
            self._purge_orphan_guide_drafts(exclude_event_id=exclude_event_id)
            return
        orphan_ids = await list_async()
        for event_id in orphan_ids:
            if event_id == exclude_event_id:
                continue
            try:
                await asyncio.to_thread(self.delete_event, event_id)
            except Exception:
                pass

    async def _resolve_data_source_id(self, data_source_id: str | None) -> str | None:
        if data_source_id is None or not str(data_source_id).strip():
            return None
        user_id = get_current_user_id()
        if user_id is None:
            raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
        from linli_workbench.services.business_data.registry import (
            DataSourceRegistry,
            require_business_data_enabled,
        )

        require_business_data_enabled()
        await DataSourceRegistry().require_accessible(data_source_id.strip(), user_id)
        return data_source_id.strip()

    async def create_event(
        self,
        title: str | None = None,
        manager_id: str | None = None,
        agent_ids: list[str] | None = None,
        *,
        guide_draft: bool = False,
        data_source_id: str | None = None,
        risk_monitor_mode: RiskMonitorMode = "strict",
        auto_proceed_enabled: bool = False,
    ) -> EventSummary:
        creator_id = get_current_user_id()
        entitlement = CatalogEntitlementService()
        allowed_agents = (
            await entitlement.allowed_agent_ids(creator_id) if creator_id is not None else None
        )
        allowed_managers = (
            await entitlement.allowed_manager_ids(creator_id) if creator_id is not None else None
        )
        if guide_draft:
            selected_manager = ManagerCatalogService().get_default()
            selected_agents: list[AgentCatalogItem] = []
            event_agents = selected_agents
        else:
            selected_manager = ManagerCatalogService().require_selectable(
                manager_id,
                allowed=allowed_managers,
            )
            selected_agents = AgentCatalogService().require_selectable(
                agent_ids or [],
                allowed=allowed_agents,
            )
            business_agents, event_agents, monitor_agent = RiskMonitorService().resolve_event_agents(
                selected_agents,
                risk_monitor_mode=risk_monitor_mode,
            )
            if not business_agents:
                raise AppError("请至少选择一名业务数字员工", status_code=422)

        n = self.store.count_events() + 1
        event_id = f"evt-{int(datetime.now().timestamp() * 1000)}"
        default_title = "未命名任务" if guide_draft else f"新任务 {n}"
        created_at = now_datetime()
        created_by_user_id = creator_id
        summary = build_event_summary(
            event_id=event_id,
            title=title or default_title,
            lifecycle=EventLifecycle.DRAFT,
            created_at=created_at,
            updated_at=created_at,
            created_by_user_id=created_by_user_id,
        )
        members = _members_from_catalog(selected_manager, event_agents)
        record = EventRecord(
            summary=summary,
            lifecycle=EventLifecycle.DRAFT,
            members=members,
            workflow=[
                WorkflowStep(
                    id="w0",
                    time="—",
                    title="等待编排",
                    desc="发送任务描述后，Manager 将生成规划。",
                    role="Manager",
                    state="pending",
                    nodeId="manager",
                    statusLabel="待编排",
                )
            ],
            files=[],
            messages=[],
            manager_id=selected_manager.id,
            candidate_agent_ids=[a.id for a in (business_agents if not guide_draft else selected_agents)],
            risk_monitor_agent_id=monitor_agent.id if not guide_draft and monitor_agent else None,
            risk_monitor_mode=risk_monitor_mode,
            auto_proceed_enabled=auto_proceed_enabled,
            guide_draft=guide_draft,
            created_by_user_id=created_by_user_id,
        )
        if data_source_id and get_settings().business_data_enabled:
            record.data_source_id = await self._resolve_data_source_id(data_source_id)
        await self.store.create_event_async(record)
        if guide_draft:
            self._schedule_purge_orphan_guide_drafts(exclude_event_id=event_id)
        return self.store._to_summary(record)

    async def submit_guide(
        self,
        event_id: str,
        *,
        title: str | None,
        manager_id: str,
        agent_ids: list[str],
        text: str,
        data_source_id: str | None = None,
        data_source_id_set: bool = False,
        participant_user_ids: list[int] | None = None,
        risk_monitor_mode: RiskMonitorMode = "strict",
        auto_proceed_enabled: bool = False,
    ) -> EventGuideSubmitResponse:
        from linli_workbench.services.message_service import MessageService
        from linli_workbench.services.notification.service import get_notification_service
        from linli_workbench.services.user_service import UserService

        record = self.store.require(event_id)
        if not record.guide_draft:
            raise ConflictError("该事件不是引导草稿，无法提交")

        creator_id = get_current_user_id()
        if (
            creator_id is not None
            and record.created_by_user_id is not None
            and record.created_by_user_id != creator_id
        ):
            raise AppError("仅任务创建者可提交引导任务", status_code=403)

        entitlement = CatalogEntitlementService()
        allowed_agents = (
            await entitlement.allowed_agent_ids(creator_id) if creator_id is not None else None
        )
        allowed_managers = (
            await entitlement.allowed_manager_ids(creator_id) if creator_id is not None else None
        )
        selected_manager = ManagerCatalogService().require_selectable(
            manager_id,
            allowed=allowed_managers,
        )
        selected_agents = AgentCatalogService().require_selectable(
            agent_ids,
            allowed=allowed_agents,
        )
        business_agents, event_agents, monitor_agent = RiskMonitorService().resolve_event_agents(
            selected_agents,
            risk_monitor_mode=risk_monitor_mode,
        )
        if not business_agents:
            raise AppError("请至少选择一名业务数字员工", status_code=422)

        record.manager_id = selected_manager.id
        record.candidate_agent_ids = [a.id for a in business_agents]
        record.risk_monitor_agent_id = monitor_agent.id if monitor_agent else None
        record.risk_monitor_mode = risk_monitor_mode
        record.auto_proceed_enabled = auto_proceed_enabled
        record.members = _members_from_catalog(selected_manager, event_agents)
        if title and title.strip():
            record.summary.title = title.strip()
        record.guide_draft = False
        if record.created_by_user_id is None:
            record.created_by_user_id = get_current_user_id()
        if data_source_id_set:
            record.data_source_id = await self._resolve_data_source_id(data_source_id)
        invitee_ids = await UserService().validate_participant_user_ids(
            participant_user_ids or []
        )
        record.participant_user_ids = invitee_ids

        self.store.sync_summary(record)
        async with self.store.get_lock(event_id):
            await self.store.persist_guide_submit_async(event_id, record)

        if invitee_ids and creator_id is not None:
            await get_notification_service().notify_event_invited(
                event_id,
                record,
                invitee_user_ids=invitee_ids,
                creator_user_id=creator_id,
                task_snippet=text,
            )

        staged = await self.store._repo().load_staged_files_async(event_id)
        staged_ids = [f.id for f in staged]
        response = await MessageService().send_user_message(
            event_id,
            text,
            file_ids=staged_ids or None,
        )
        summary = self.store._to_summary(self.store.require(event_id))
        return EventGuideSubmitResponse(
            summary=summary,
            message=response.message,
            delivery=response.delivery,
        )

    async def patch_event(self, event_id: str, body: EventPatch) -> EventSummary:
        await require_visible_core_async(event_id, store=self.store)
        async with self.store.get_lock(event_id):
            record = self.store.require(event_id)
            if body.title is not None:
                normalized = body.title.strip()
                if not normalized:
                    raise AppError("标题不能为空", status_code=422)
                record.summary.title = normalized
                await self.store.append_audit_entry_async(
                    event_id,
                    record,
                    AuditLogRecord(
                        action="event.renamed",
                        at=now_datetime(),
                        payload={"event_id": event_id, "title": normalized},
                    ),
                )
            if "data_source_id" in body.model_fields_set:
                record.data_source_id = await self._resolve_data_source_id(body.data_source_id)
            touch_event_activity(record)
            self.store.sync_summary(record)

            if (
                "data_source_id" in body.model_fields_set
                and body.title is None
            ):
                await self.store.update_data_source_id_async(
                    event_id, record.data_source_id, record
                )
            else:
                await self.store.persist_lifecycle_async(event_id, record)

            summary = self.store._to_summary(record)
        await self.ws.broadcast(event_id, "event.updated", api_dict(summary))
        return summary

    async def update_title(self, event_id: str, title: str) -> EventSummary:
        return await self.patch_event(event_id, EventPatch(title=title))

    async def accept(self, event_id: str) -> EventSummary:
        await require_visible_core_async(event_id, store=self.store)
        async with self.store.get_lock(event_id):
            record = self.store.require(event_id)
            if record.lifecycle in (
                EventLifecycle.AWAITING_ACCEPTANCE,
                EventLifecycle.EXECUTING,
            ):
                if record.lifecycle == EventLifecycle.EXECUTING:
                    last_run = record.workflow_runs[-1] if record.workflow_runs else None
                    if last_run is None or last_run.status != "completed":
                        raise ConflictError("工作流尚未成功结束，无法验收")
                    if unresolved_pending_human_actions(record):
                        raise ConflictError("当前不可验收，请待工作流成功结束且无待处理事项")
            else:
                raise ConflictError(
                    f"当前状态「{LIFECYCLE_LABELS[record.lifecycle]}」不允许验收"
                )
            record.lifecycle = EventStateMachine.transition(record.lifecycle, "accept")
            touch_event_activity(record)
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="event.accepted",
                    at=now_datetime(),
                    payload={"event_id": event_id},
                ),
            )
            try:
                from linli_workbench.services.agent_memory_service import AgentMemoryService
                from linli_workbench.domain.message_routing import collect_user_task_context

                memory_service = AgentMemoryService()
                task_text, _ = collect_user_task_context(record)
                manager = ManagerCatalogService().resolve_for_event(record.manager_id)
                manager_agent_id = manager.qwenpaw_agent_id or manager.id
                manager_learned_count = 0
                if task_text and manager_agent_id:
                    await memory_service.remember_accepted_manager_plan(
                        record,
                        manager_agent_id=manager_agent_id,
                        task_text=task_text,
                    )
                    manager_learned_count = 1
                worker_learned_count = await memory_service.remember_accepted_event(record)
                reinforced_count = await memory_service.reinforce_accepted_reused_memories(record)
                await self.store.append_audit_entry_async(
                    event_id,
                    record,
                    AuditLogRecord(
                        action="agent.memory_learned",
                        at=now_datetime(),
                        payload={
                            "event_id": event_id,
                            "managerLearnedCount": manager_learned_count,
                            "workerLearnedCount": worker_learned_count,
                            "reinforcedCount": reinforced_count,
                            "learnedCount": manager_learned_count + worker_learned_count,
                            "trigger": "event.accepted",
                        },
                    ),
                )
            except Exception as exc:
                await self.store.append_audit_entry_async(
                    event_id,
                    record,
                    AuditLogRecord(
                        action="agent.memory_learn_failed",
                        at=now_datetime(),
                        payload={"event_id": event_id, "error": str(exc)[:500]},
                    ),
                )
            self.store.sync_summary(record)
            await self.store.persist_lifecycle_async(event_id, record)
            summary = self.store._to_summary(record)
        await self.ws.broadcast(event_id, "event.updated", api_dict(summary))
        return summary

    def delete_event(self, event_id: str) -> None:
        from linli_workbench.persistence.db.sync_bridge import run_async
        from linli_workbench.services.event_access import require_visible_async

        try:
            record = run_async(require_visible_async(event_id, store=self.store))
        except Exception:
            return
        require_event_owner(record)
        record = self.store.get(event_id)
        if record is None:
            return
        get_file_service().delete_all_for_event(event_id, record)
        with self.store.hold_persist_lock(event_id):
            self.store.locks.pop(event_id, None)
            self.store.repository.delete(event_id)
        self.store._thread_locks.pop(event_id, None)
