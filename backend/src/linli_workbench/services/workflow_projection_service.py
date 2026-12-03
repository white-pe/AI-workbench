from __future__ import annotations

import asyncio

from linli_workbench.core.config import get_settings
from linli_workbench.domain.agent_protocol import (
    message_body_for_card_display,
    strip_incomplete_protocol_tail,
)
from linli_workbench.domain.agent_stream import AgentStreamEvent
from linli_workbench.domain.workflow_graph_projection import build_workflow_edges
from linli_workbench.domain.workflow_spec import WorkflowSpec
from linli_workbench.domain.workflow_steps import normalize_workflow_steps
from linli_workbench.persistence.memory_store import get_store, now_datetime, now_time
from linli_workbench.persistence.records import EventRecord
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.schemas.serialization import api_dict
from linli_workbench.schemas.workbench import MessageAgent, StreamPart, WorkflowStep
from linli_workbench.services.manager_catalog_service import ManagerCatalogService
from linli_workbench.services.file_service import get_file_service

PROTOCOL_RETRY_STATUS_TITLE = "protocol_retry"
EXECUTING_STATUS_LABEL = "执行中"
PROTOCOL_RETRY_STATUS_LABEL = "校验重试中"


class WorkflowProjectionService:
    def __init__(self) -> None:
        self.store = get_store()
        self.ws = get_ws_manager()

    @staticmethod
    def pending_human_actions_payload(record: EventRecord) -> list[dict]:
        return list(record.pending_human_actions)

    async def broadcast_pending_actions(self, event_id: str) -> None:
        record = await self.store.require_async(event_id)
        await self.ws.broadcast(
            event_id,
            "pending_actions.updated",
            {
                "eventId": event_id,
                "pendingHumanActions": self.pending_human_actions_payload(record),
            },
        )

    def preview_steps(self, record: EventRecord, spec: WorkflowSpec) -> list[WorkflowStep]:
        manager = ManagerCatalogService().resolve_for_event(record.manager_id)
        return normalize_workflow_steps(
            [
            WorkflowStep(
                id="w-mgr",
                time=now_time(),
                title="任务理解与编排",
                desc=f"{manager.name} 已完成意图链编排。",
                role=manager.name,
                state="done",
                nodeId="manager",
                statusLabel="已完成",
                latestOutput="已完成任务理解、风险要点梳理与意图链编排。",
            ),
            *[
                WorkflowStep(
                    id=f"w-{node.id}",
                    time="—",
                    title=node.title,
                    desc=node.description or f"由 {node.agent_name} 执行。",
                    role=node.agent_name,
                    state="pending",
                    nodeId=node.id,
                    agentId=node.agent_id,
                    statusLabel="待执行",
                )
                for node in spec.nodes
                if node.kind == "agent"
            ],
            ]
        )

    async def publish_preview(self, event_id: str, record: EventRecord, spec: WorkflowSpec) -> None:
        record.workflow = self.preview_steps(record, spec)
        record.workflow_edges = build_workflow_edges(spec)
        await self.store.persist_workflow_graph_async(event_id, record)
        steps = normalize_workflow_steps(record.workflow)
        await self.ws.broadcast(event_id, "workflow.updated", [s.model_dump() for s in steps])

    @staticmethod
    def mark_skipped_branch_steps(record: EventRecord) -> None:
        run = record.workflow_runs[-1] if record.workflow_runs else None
        executed = set(run.outputs.keys()) if run and run.outputs else set()
        for step in record.workflow:
            node_id = step.nodeId
            if not node_id or node_id in executed or step.state != "pending":
                continue
            step.state = "skipped"
            step.statusLabel = "未执行（备选路径）"

    async def workflow_completed(self, event_id: str) -> None:
        record = await self.store.require_async(event_id)
        self.mark_skipped_branch_steps(record)
        self.store.sync_summary(record)
        await self.store.persist_workflow_milestone_async(event_id, record)
        await self.ws.broadcast(
            event_id, "event.updated", api_dict(self.store._to_summary(record))
        )

    async def workflow_failed(self, event_id: str, error: str) -> None:
        record = await self.store.require_async(event_id)
        self.store.sync_summary(record)
        await self.store.persist_workflow_milestone_async(event_id, record)
        await self.ws.broadcast(
            event_id, "event.updated", api_dict(self.store._to_summary(record))
        )

    async def stream_started(
        self,
        event_id: str,
        *,
        message_id: str,
        actor_name: str,
        actor_role: str,
        actor_type: str,
        node_id: str | None = None,
        agent_id: str | None = None,
        summary: str = "正在输出…",
        workflow_node_id: str | None = None,
        status_label: str | None = None,
        execution_phase: str | None = None,
        linked_message_id: str | None = None,
    ) -> MessageAgent:
        record = await self.store.require_async(event_id)
        message = self._upsert_stream_message(
            record,
            message_id=message_id,
            actor_name=actor_name,
            actor_role=actor_role,
            actor_type=actor_type,
            node_id=node_id,
            agent_id=agent_id,
            summary=summary,
            status="running",
            status_label=status_label or "执行中",
            execution_phase=execution_phase,
            linked_message_id=linked_message_id,
        )
        workflow_updated = False
        if workflow_node_id is not None:
            self._patch_step_detail(
                record,
                workflow_node_id,
                state="active",
                status_label="执行中",
                started_at=now_datetime(),
                latest_output=summary,
                message_id=message.id,
            )
            workflow_updated = True
        if workflow_updated:
            record.workflow = normalize_workflow_steps(record.workflow)
        step_row_id = f"w-{workflow_node_id}" if workflow_node_id else None
        await self.store.persist_node_start_async(
            event_id, record, message, workflow_step_id=step_row_id
        )
        await self.ws.broadcast(
            event_id,
            "message.stream.started",
            {
                "eventId": event_id,
                "messageId": message.id,
                "nodeId": node_id,
                "agentId": agent_id,
                "actorName": actor_name,
                "actorType": actor_type,
                "message": message.model_dump(),
            },
        )
        if workflow_updated:
            await self.ws.broadcast(event_id, "workflow.updated", [s.model_dump() for s in record.workflow])
        return message

    async def emit_protocol_retry_boundary(
        self,
        event_id: str,
        message_id: str,
        *,
        attempt: int,
        max_attempts: int,
    ) -> None:
        """Clear card body text and append a system retry marker before the next model attempt."""
        record = await self.store.require_async(event_id)
        message = next(
            (m for m in record.messages if isinstance(m, MessageAgent) and m.id == message_id),
            None,
        )
        if message is None:
            return

        message.statusLabel = PROTOCOL_RETRY_STATUS_LABEL

        await self.stream_delta(
            event_id,
            message_id=message_id,
            event=AgentStreamEvent(type="text", snapshot="", status="running"),
        )

        retry_text = (
            f"结果格式异常，正在自动重试（{attempt}/{max_attempts}）…"
        )
        await self.stream_delta(
            event_id,
            message_id=message_id,
            event=AgentStreamEvent(
                type="status",
                title=PROTOCOL_RETRY_STATUS_TITLE,
                delta=retry_text,
                status="done",
                raw={"attempt": attempt},
            ),
        )

    async def stream_delta(
        self,
        event_id: str,
        *,
        message_id: str,
        event: AgentStreamEvent,
        node_id: str | None = None,
        raw_text_passthrough: bool = False,
    ) -> None:
        record = await self.store.require_async(event_id)
        message = next(
            (m for m in record.messages if isinstance(m, MessageAgent) and m.id == message_id),
            None,
        )
        if message is None:
            return

        if event.type != "text":
            self._finalize_open_text_parts(message)

        text_part_id: str | None = None
        if event.type == "text":
            active_text = self._active_text_part(message)
            text_part_id = active_text.id if active_text is not None else self._next_text_part_id(message)

        part = self._stream_part(message, event, text_part_id=text_part_id)
        existing = next((p for p in message.streamParts if p.id == part.id), None)
        if existing is None:
            message.streamParts.append(part)
            merged_part = part
        else:
            if event.is_snapshot:
                existing.content = part.content
            elif event.type == "text":
                existing.content = self._merge_text(existing.content or "", part.content or "")
            else:
                existing.content = part.content or existing.content
            existing.title = part.title or existing.title
            existing.toolName = part.toolName or existing.toolName
            existing.toolInput = part.toolInput if part.toolInput is not None else existing.toolInput
            existing.toolOutput = part.toolOutput if part.toolOutput is not None else existing.toolOutput
            existing.toolCallId = part.toolCallId or existing.toolCallId
            existing.status = part.status or existing.status
            existing.at = part.at
            merged_part = existing

        if event.type == "text" and event.is_snapshot:
            merged_part.content = event.text or ""
        if event.type == "text" and merged_part.content and not raw_text_passthrough:
            tail_stripped = strip_incomplete_protocol_tail(merged_part.content)
            merged_part.content = message_body_for_card_display(
                tail_stripped,
                allow_summary_fallback=False,
            )

        if event.type == "error" and event.text:
            message.summary = event.text
            message.status = "running"
            message.statusLabel = "异常"

        if (
            event.type != "status"
            and message.status == "running"
            and message.statusLabel == PROTOCOL_RETRY_STATUS_LABEL
            and not (event.type == "text" and not (event.text or "").strip())
        ):
            message.statusLabel = EXECUTING_STATUS_LABEL

        message.streamParts.sort(key=lambda p: p.sequence)
        payload: dict = {
            "eventId": event_id,
            "messageId": message.id,
            "nodeId": message.nodeId,
            "agentId": message.agentId,
            "actorName": message.author,
            "actorType": message.actorType,
            "part": merged_part.model_dump(),
            "summary": message.summary,
        }
        if message.status == "running":
            payload["statusLabel"] = message.statusLabel
        if event.type == "tool_result" and event.status == "done":
            await self.store.persist_message_async(event_id, record, message)
        await self.ws.broadcast(event_id, "message.stream.delta", payload)

        if event.type == "tool_result" and event.status == "done":
            settings = get_settings()
            if merged_part.toolName == settings.send_file_tool_name:
                get_file_service()._schedule_send_file_ingest_task(
                    event_id,
                    get_file_service().ingest_send_file_part_if_ready(
                        event_id,
                        message_id,
                        merged_part,
                        node_id=message.nodeId,
                        actor_name=message.author,
                    ),
                )
            elif merged_part.toolName == settings.browser_use_tool_name:
                get_file_service()._schedule_send_file_ingest_task(
                    event_id,
                    get_file_service().ingest_screenshot_part_if_ready(
                        event_id,
                        message_id,
                        merged_part,
                        node_id=message.nodeId,
                        actor_name=message.author,
                    ),
                )

    async def stream_completed(
        self,
        event_id: str,
        *,
        message_id: str,
        final_summary: str,
        failed: bool = False,
        status: str | None = None,
        status_label: str | None = None,
        workflow_node_id: str | None = None,
        workflow_step_state: str | None = None,
        display_text: str | None = None,
        protocol_payload: dict | None = None,
        protocol_parse_status: str | None = None,
    ) -> None:
        record = await self.store.require_async(event_id)
        message = next(
            (m for m in record.messages if isinstance(m, MessageAgent) and m.id == message_id),
            None,
        )
        if message is None:
            return
        resolved_display = display_text if display_text is not None else message.displayText
        message.summary = final_summary or message.summary or "（无文本输出）"
        message.displayText = resolved_display
        message.protocolPayload = protocol_payload if protocol_payload is not None else message.protocolPayload
        message.protocolParseStatus = protocol_parse_status or message.protocolParseStatus
        message.status = status or ("running" if failed else "done")  # type: ignore[assignment]
        message.statusLabel = status_label or ("异常" if failed else "已完成")

        if resolved_display:
            text_parts = [p for p in message.streamParts if p.type == "text"]
            if text_parts:
                for segment in text_parts:
                    segment.status = "done"
                if len(text_parts) == 1:
                    text_parts[0].content = resolved_display
            else:
                message.streamParts.append(
                    StreamPart(
                        id=f"{message.id}-text",
                        type="text",
                        content=resolved_display,
                        status="done",
                        sequence=len(message.streamParts) + 1,
                        at=now_time(),
                    )
                )
                message.streamParts.sort(key=lambda p: p.sequence)

        workflow_updated = False
        if workflow_node_id is not None:
            if workflow_step_state is not None:
                step_state = workflow_step_state
            elif message.status == "pending":
                step_state = "active"
            else:
                step_state = "done"
            completed_at = now_datetime() if step_state == "done" else None
            self._patch_step_detail(
                record,
                workflow_node_id,
                state=step_state,  # type: ignore[arg-type]
                status_label=message.statusLabel,
                started_at=now_datetime() if step_state == "active" else None,
                completed_at=completed_at,
                latest_output=message.summary,
                message_id=message.id,
            )
            workflow_updated = True
        if workflow_updated:
            record.workflow = normalize_workflow_steps(record.workflow)

        step_row_id = f"w-{workflow_node_id}" if workflow_node_id else None
        await self.store.persist_node_end_async(
            event_id, record, message, workflow_step_id=step_row_id
        )
        await self.ws.broadcast(
            event_id,
            "message.stream.failed" if failed else "message.stream.completed",
            {
                "eventId": event_id,
                "messageId": message.id,
                "finalSummary": message.summary,
                "status": message.status,
                "statusLabel": message.statusLabel,
                "message": message.model_dump(),
                "pendingHumanActions": self.pending_human_actions_payload(record),
            },
        )
        if workflow_updated:
            await self.ws.broadcast(event_id, "workflow.updated", [s.model_dump() for s in record.workflow])

    def _patch_step_detail(
        self,
        record: EventRecord,
        node_id: str,
        *,
        state: str,
        status_label: str,
        started_at: str | None = None,
        completed_at: str | None = None,
        latest_output: str | None = None,
        message_id: str | None = None,
    ) -> None:
        step_id = f"w-{node_id}"
        for step in record.workflow:
            if step.id == step_id:
                step.state = state  # type: ignore[assignment]
                step.statusLabel = status_label
                if state == "active":
                    step.time = now_time()
                    step.startedAt = step.startedAt or started_at
                if completed_at is not None:
                    step.completedAt = completed_at
                if latest_output is not None:
                    step.latestOutput = latest_output
                if message_id is not None:
                    step.messageId = message_id
                return

    def _upsert_stream_message(
        self,
        record: EventRecord,
        *,
        message_id: str,
        actor_name: str,
        actor_role: str,
        actor_type: str,
        node_id: str | None,
        agent_id: str | None,
        summary: str,
        status: str,
        status_label: str,
        execution_phase: str | None = None,
        linked_message_id: str | None = None,
    ) -> MessageAgent:
        existing = next((m for m in record.messages if isinstance(m, MessageAgent) and m.id == message_id), None)
        if existing is None:
            existing = MessageAgent(
                id=message_id,
                at=now_time(),
                author=actor_name,
                authorRole=actor_role,
                summary=summary,
                statusLabel=status_label,
                status=status,  # type: ignore[arg-type]
                actorType=actor_type,  # type: ignore[arg-type]
                nodeId=node_id,
                agentId=agent_id,
                executionPhase=execution_phase,  # type: ignore[arg-type]
                linkedMessageId=linked_message_id,
            )
            record.messages.append(existing)
        else:
            existing.summary = summary
            existing.status = status  # type: ignore[assignment]
            existing.statusLabel = status_label
            existing.actorType = actor_type  # type: ignore[assignment]
            existing.nodeId = node_id or existing.nodeId
            existing.agentId = agent_id or existing.agentId
            existing.streamParts = []
            existing.displayText = None
            existing.protocolPayload = None
            existing.protocolParseStatus = None
            if execution_phase is not None:
                existing.executionPhase = execution_phase  # type: ignore[assignment]
            if linked_message_id is not None:
                existing.linkedMessageId = linked_message_id
        return existing

    @staticmethod
    def _finalize_open_text_parts(message: MessageAgent) -> None:
        for part in message.streamParts:
            if part.type == "text" and part.status == "running":
                part.status = "done"

    @staticmethod
    def _active_text_part(message: MessageAgent) -> StreamPart | None:
        text_parts = [p for p in message.streamParts if p.type == "text"]
        if not text_parts:
            return None
        last = max(text_parts, key=lambda p: p.sequence)
        if last.status == "running":
            return last
        return None

    @staticmethod
    def _next_text_part_id(message: MessageAgent) -> str:
        count = sum(1 for p in message.streamParts if p.type == "text")
        if count == 0:
            return f"{message.id}-text"
        return f"{message.id}-text-{count + 1}"

    def _stream_part(
        self,
        message: MessageAgent,
        event: AgentStreamEvent,
        *,
        text_part_id: str | None = None,
    ) -> StreamPart:
        raw_sequence = event.raw.get("sequence_number")
        sequence = raw_sequence if isinstance(raw_sequence, int) else len(message.streamParts) + 1
        call_id = self._tool_call_id(event)
        if event.type == "text":
            part_id = text_part_id or self._next_text_part_id(message)
        elif event.type == "thought":
            key = self._stream_segment_key(event, sequence)
            part_id = f"{message.id}-thought-{key}"
        elif event.type == "status" and event.title == PROTOCOL_RETRY_STATUS_TITLE:
            attempt = event.raw.get("attempt")
            if isinstance(attempt, int):
                part_id = f"{message.id}-protocol-retry-{attempt}"
            else:
                part_id = f"{message.id}-protocol-retry-{sequence}"
        elif event.type in ("tool_call", "tool_result") and call_id:
            part_id = f"{message.id}-{event.type}-{call_id}"
        else:
            part_id = f"{message.id}-{event.type}-{sequence}"
        status = event.status
        if event.type == "text" and status != "done":
            status = "running"
        return StreamPart(
            id=part_id,
            type=event.type,
            title=event.title,
            content=event.text or None,
            toolName=event.tool_name,
            toolCallId=call_id,
            toolInput=event.tool_input,
            toolOutput=event.tool_output,
            status=status,
            sequence=sequence,
            at=now_time(),
        )

    @staticmethod
    def _stream_segment_key(event: AgentStreamEvent, sequence: int) -> str | int:
        msg_id = event.raw.get("msg_id")
        if isinstance(msg_id, str) and msg_id:
            return msg_id
        raw_sequence = event.raw.get("sequence_number")
        if isinstance(raw_sequence, int):
            return raw_sequence
        return sequence

    @staticmethod
    def _tool_call_id(event: AgentStreamEvent) -> str | None:
        data = event.raw.get("data")
        if not isinstance(data, dict):
            return None
        call_id = data.get("call_id")
        return call_id if isinstance(call_id, str) and call_id else None

    @staticmethod
    def _merge_text(current: str, chunk: str) -> str:
        if not current:
            return chunk
        if chunk.startswith(current):
            return chunk
        if current.endswith(chunk):
            return current
        return current + chunk
