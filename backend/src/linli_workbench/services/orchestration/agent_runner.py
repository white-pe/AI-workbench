from __future__ import annotations

import logging
import re
from typing import Literal

logger = logging.getLogger(__name__)

from linli_workbench.core.exceptions import WorkflowCancelledError
from linli_workbench.domain.agent_stream import AgentStreamEvent
from linli_workbench.domain.agent_turn import AgentTurnContext
from linli_workbench.domain.workflow_spec import AgentSessionRecord, AuditLogRecord, WorkflowNode
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.services.session_keys import (
    build_converter_session_id,
    build_worker_session_id,
    converter_session_key,
    resolve_agent_session,
    worker_session_key,
)
from linli_workbench.services.protocol_retry import (
    MAX_PROTOCOL_RETRIES,
    ProtocolKind,
    build_retry_suffix,
    parse_for_kind,
    protocol_parse_error_for_kind,
)

StreamMode = Literal["worker", "manager"]


class AgentRunnerMixin:
    def _resolve_agent_session(
        self,
        record: EventRecord,
        node: WorkflowNode,
    ) -> AgentSessionRecord:
        if not node.agent_id:
            raise ValueError(f"业务节点 {node.id} 缺少 agent_id")
        event_id = record.summary.id
        agent_id = node.agent_id
        key = worker_session_key(agent_id)
        existing = record.agent_sessions.get(key)
        now = now_datetime()
        if existing is not None:
            existing.updated_at = now
            existing.agent_id = agent_id
            return existing
        return resolve_agent_session(
            record,
            key,
            agent_id=agent_id,
            session_id=build_worker_session_id(event_id, agent_id),
            user_id=self._current_user_key(),
            channel=self.settings.qwenpaw_default_channel,
        )

    def _resolve_converter_session(
        self,
        record: EventRecord,
        node: WorkflowNode,
        *,
        manager_agent_id: str,
    ) -> AgentSessionRecord:
        event_id = record.summary.id
        key = converter_session_key(node.id)
        existing = record.agent_sessions.get(key)
        now = now_datetime()
        if existing is not None:
            existing.updated_at = now
            existing.agent_id = manager_agent_id
            return existing
        return resolve_agent_session(
            record,
            key,
            agent_id=manager_agent_id,
            session_id=build_converter_session_id(event_id, node.id),
            user_id=self._current_user_key(),
            channel=self.settings.qwenpaw_default_channel,
        )

    def rotate_agent_session(
        self,
        record: EventRecord,
        agent_id: str,
        *,
        event_id: str,
    ) -> tuple[AgentSessionRecord, str | None]:
        """Start a fresh CoPaw session; clears prompt delta digests."""
        existing = record.agent_sessions.get(agent_id)
        old_session_id = existing.session_id if existing else None
        now = now_datetime()
        base = f"linli:{event_id}:{agent_id}"
        new_session_id = self._next_rotated_session_id(base, existing)
        session = AgentSessionRecord(
            agent_id=agent_id,
            session_id=new_session_id,
            user_id=self._current_user_key(),
            channel=self.settings.qwenpaw_default_channel,
            created_at=existing.created_at if existing else now,
            updated_at=now,
            last_context_stable_digest=None,
            last_context_node_id=None,
        )
        record.agent_sessions[agent_id] = session
        return session, old_session_id

    def rotate_node_execution_sessions(
        self,
        record: EventRecord,
        node: WorkflowNode,
        *,
        event_id: str,
        manager_agent_id: str,
    ) -> dict[str, str | None]:
        """Rotate worker + converter sessions for a node; returns old session ids."""
        rotated: dict[str, str | None] = {}
        if node.agent_id:
            _, worker_old = self.rotate_agent_session(
                record,
                node.agent_id,
                event_id=event_id,
            )
            rotated["worker"] = worker_old
        else:
            rotated["worker"] = None
        now = now_datetime()
        conv_key = converter_session_key(node.id)
        conv_existing = record.agent_sessions.get(conv_key)
        conv_old = conv_existing.session_id if conv_existing else None
        conv_base = build_converter_session_id(event_id, node.id)
        conv_new = self._next_rotated_session_id(conv_base, conv_existing)
        record.agent_sessions[conv_key] = AgentSessionRecord(
            agent_id=manager_agent_id,
            session_id=conv_new,
            user_id=self._current_user_key(),
            channel=self.settings.qwenpaw_default_channel,
            created_at=conv_existing.created_at if conv_existing else now,
            updated_at=now,
            last_context_stable_digest=None,
            last_context_node_id=None,
        )
        rotated["converter"] = conv_old
        return rotated

    @staticmethod
    def _next_rotated_session_id(
        base: str,
        existing: AgentSessionRecord | None,
    ) -> str:
        if existing is None:
            return f"{base}:r1"
        sid = existing.session_id
        match = re.search(r":r(\d+)$", sid)
        if match:
            next_n = int(match.group(1)) + 1
            prefix = sid[: match.start()]
            return f"{prefix}:r{next_n}"
        if sid.startswith(base):
            return f"{base}:r1"
        return f"{base}:r1"

    async def _publish_default_manager_stream(
        self,
        record: EventRecord,
        event_id: str,
        user_text: str,
        manager,
        *,
        message_id: str,
    ) -> None:
        turn = AgentTurnContext(
            message_id=message_id,
            actor_name=manager.name,
            actor_role=manager.role,
            actor_type="manager",
            agent_id=manager.qwenpaw_agent_id or manager.id,
            node_id="manager",
            workflow_node_id=None,
            initial_summary="Manager 正在理解任务…",
        )
        await self._run_agent_turn_with_events(
            event_id,
            turn,
            [
                AgentStreamEvent(
                    type="thought",
                    delta=f"正在根据任务描述和已选 Agent 生成协作路径：{user_text[:80]}",
                    status="running",
                ),
                AgentStreamEvent(
                    type="text",
                    delta="已完成任务理解、风险要点梳理与意图链编排。",
                    status="done",
                ),
            ],
            final_summary="已完成任务理解、风险要点梳理与意图链编排。",
        )

    async def _run_worker_turn(
        self,
        event_id: str,
        ctx: AgentTurnContext,
        *,
        task_text: str,
        session: AgentSessionRecord,
    ) -> str:
        """Stream worker output; return text parts only (for converter input)."""
        await self.projection.stream_started(
            event_id,
            message_id=ctx.message_id,
            actor_name=ctx.actor_name,
            actor_role=ctx.actor_role,
            actor_type=ctx.actor_type,
            node_id=ctx.node_id,
            agent_id=ctx.agent_id,
            summary=ctx.initial_summary,
            workflow_node_id=ctx.workflow_node_id,
            execution_phase=ctx.execution_phase or "worker",
            linked_message_id=ctx.linked_message_id,
        )
        try:
            return await self._run_protocol_stream_turn(
                event_id,
                ctx,
                base_prompt=task_text,
                session=session,
                protocol=None,
                stream_mode="worker",
            )
        except WorkflowCancelledError:
            raise
        except Exception as exc:
            await self.projection.stream_completed(
                event_id,
                message_id=ctx.message_id,
                final_summary=str(exc),
                failed=True,
                workflow_node_id=ctx.workflow_node_id,
            )
            raise

    async def _run_manager_planning_turn(
        self,
        event_id: str,
        ctx: AgentTurnContext,
        *,
        task_text: str,
        session: AgentSessionRecord,
    ) -> str:
        """Collect text, thought, and tool output for manager_plan parsing."""
        await self.projection.stream_started(
            event_id,
            message_id=ctx.message_id,
            actor_name=ctx.actor_name,
            actor_role=ctx.actor_role,
            actor_type=ctx.actor_type,
            node_id=ctx.node_id,
            agent_id=ctx.agent_id,
            summary=ctx.initial_summary,
            workflow_node_id=ctx.workflow_node_id,
        )
        try:
            return await self._run_protocol_stream_turn(
                event_id,
                ctx,
                base_prompt=task_text,
                session=session,
                protocol=ProtocolKind.MANAGER,
                stream_mode="manager",
            )
        except WorkflowCancelledError:
            raise
        except Exception as exc:
            await self.projection.stream_completed(
                event_id,
                message_id=ctx.message_id,
                final_summary=str(exc),
                failed=True,
                workflow_node_id=ctx.workflow_node_id,
            )
            raise

    async def _run_protocol_stream_turn(
        self,
        event_id: str,
        ctx: AgentTurnContext,
        *,
        base_prompt: str,
        session: AgentSessionRecord,
        protocol: ProtocolKind | None,
        stream_mode: StreamMode,
    ) -> str:
        prompt = base_prompt
        last_text = ""
        parse_error: str | None = None
        max_attempts = (MAX_PROTOCOL_RETRIES + 1) if protocol is not None else 1

        for attempt in range(max_attempts):
            last_text = await self._collect_dispatch_stream(
                event_id,
                ctx,
                task_text=prompt,
                session=session,
                stream_mode=stream_mode,
                raw_text_passthrough=protocol is None and stream_mode == "worker",
            )
            if protocol is None:
                return last_text

            if parse_for_kind(protocol, last_text) is not None:
                return last_text

            parse_error = protocol_parse_error_for_kind(protocol, last_text)
            if attempt >= MAX_PROTOCOL_RETRIES:
                return last_text

            await self.projection.emit_protocol_retry_boundary(
                event_id,
                ctx.message_id,
                attempt=attempt + 1,
                max_attempts=max_attempts,
            )
            prompt = base_prompt + build_retry_suffix(protocol, parse_error=parse_error)

        return last_text

    async def _collect_dispatch_stream(
        self,
        event_id: str,
        ctx: AgentTurnContext,
        *,
        task_text: str,
        session: AgentSessionRecord,
        stream_mode: StreamMode,
        raw_text_passthrough: bool = False,
    ) -> str:
        text_buf = ""
        thought_buf = ""
        tool_buf = ""
        async for result in self.dispatch.run_stream(
            agent_id=ctx.agent_id or "",
            agent_name=ctx.actor_name,
            task_text=task_text,
            session_id=session.session_id,
            user_id=session.user_id,
        ):
            await self._raise_if_cancelled(event_id)
            event = self._coerce_stream_event(result)
            chunk = event.text
            if chunk:
                if event.type == "text":
                    text_buf = self.dispatch._merge_stream_text(
                        text_buf, chunk, is_snapshot=event.is_snapshot
                    )
                elif event.type == "thought":
                    thought_buf = self.dispatch._merge_stream_text(
                        thought_buf, chunk, is_snapshot=event.is_snapshot
                    )
                elif event.type == "tool_result":
                    tool_buf = self.dispatch._merge_stream_text(
                        tool_buf, chunk, is_snapshot=event.is_snapshot
                    )
            await self.projection.stream_delta(
                event_id,
                message_id=ctx.message_id,
                event=event,
                node_id=ctx.node_id,
                raw_text_passthrough=raw_text_passthrough,
            )
        if stream_mode == "manager":
            return self._combine_manager_protocol_text(text_buf, thought_buf, tool_buf)
        return text_buf

    async def run_dispatch_text_with_protocol(
        self,
        *,
        agent_id: str,
        agent_name: str,
        task_text: str,
        session: AgentSessionRecord,
        protocol: ProtocolKind,
        event_id: str | None = None,
    ) -> str:
        """Non-streaming collect with protocol retry (e.g. risk monitor)."""
        prompt = task_text
        last_text = ""
        parse_error: str | None = None
        for attempt in range(MAX_PROTOCOL_RETRIES + 1):
            last_text = await self.dispatch.run(
                agent_id=agent_id,
                agent_name=agent_name,
                task_text=prompt,
                session_id=session.session_id,
                user_id=session.user_id,
            )
            if parse_for_kind(protocol, last_text) is not None:
                return last_text
            parse_error = protocol_parse_error_for_kind(protocol, last_text)
            if attempt >= MAX_PROTOCOL_RETRIES:
                break
            prompt = task_text + build_retry_suffix(protocol, parse_error=parse_error)
        if event_id and parse_error:
            record = await self.store.require_async(event_id)
            await self.store.append_audit_entry_async(
                event_id,
                record,
                AuditLogRecord(
                    action="risk_monitor.protocol_parse_failed",
                    at=now_datetime(),
                    payload={"parseError": parse_error[:500]},
                ),
            )
            logger.warning(
                "manager_planning protocol parse failed",
                extra={
                    "linli_role": "manager_planning",
                    "event_id": event_id,
                    "parse_error": parse_error[:500],
                },
            )
        return last_text

    @staticmethod
    def _combine_manager_protocol_text(text: str, thought: str, tool: str) -> str:
        parts = [segment.strip() for segment in (text, thought, tool) if segment and segment.strip()]
        return "\n\n".join(parts)

    async def _run_agent_turn_with_events(
        self,
        event_id: str,
        ctx: AgentTurnContext,
        events: list[AgentStreamEvent],
        *,
        final_summary: str,
    ) -> str:
        await self.projection.stream_started(
            event_id,
            message_id=ctx.message_id,
            actor_name=ctx.actor_name,
            actor_role=ctx.actor_role,
            actor_type=ctx.actor_type,
            node_id=ctx.node_id,
            agent_id=ctx.agent_id,
            summary=ctx.initial_summary,
            workflow_node_id=ctx.workflow_node_id,
        )
        final_text = ""
        for event in events:
            text = self.dispatch._stream_text(event)
            if text:
                final_text = self.dispatch._merge_stream_text(
                    final_text, text, is_snapshot=event.is_snapshot
                )
            await self.projection.stream_delta(
                event_id,
                message_id=ctx.message_id,
                event=event,
                node_id=ctx.node_id,
            )
        await self.projection.stream_completed(
            event_id,
            message_id=ctx.message_id,
            final_summary=final_summary,
        )
        return final_text

    @staticmethod
    def _coerce_stream_event(result: AgentStreamEvent | str) -> AgentStreamEvent:
        if isinstance(result, AgentStreamEvent):
            return result
        return AgentStreamEvent(type="text", delta=result, status="running")

    @staticmethod
    def _partition_agent_artifacts(artifacts: list[dict]) -> tuple[list[dict], list[dict]]:
        ingestable: list[dict] = []
        legacy: list[dict] = []
        for artifact in artifacts:
            url = artifact.get("url")
            local_path = artifact.get("localPath")
            object_key = artifact.get("objectKey")
            if isinstance(url, str) and url.strip().lower().startswith(("http://", "https://")):
                ingestable.append(artifact)
            elif isinstance(local_path, str) and local_path.strip():
                ingestable.append(artifact)
            elif isinstance(object_key, str) and object_key.strip():
                legacy.append(artifact)
        return ingestable, legacy
