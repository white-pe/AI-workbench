from __future__ import annotations

import logging
import time
from contextlib import aclosing
from typing import AsyncIterator

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError
from linli_workbench.domain.agent_stream import AgentStreamEvent
from linli_workbench.integrations.qwenpaw import QwenPawClient
from linli_workbench.integrations.agentscope_runtime import AgentScopeRuntime
from linli_workbench.observability.context import bind_context
from linli_workbench.observability.metrics import alerts, metrics
from linli_workbench.services.protocol_prompt import is_workbench_protocol_prompt

logger = logging.getLogger(__name__)


class AgentDispatch:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._qwenpaw = QwenPawClient()
        self._agentscope = AgentScopeRuntime(self.settings)

    async def run(
        self,
        *,
        agent_id: str,
        agent_name: str,
        task_text: str,
        session_id: str,
        user_id: str = "demo-user",
    ) -> str:
        result = ""
        async for event in self.run_stream(
            agent_id=agent_id,
            agent_name=agent_name,
            task_text=task_text,
            session_id=session_id,
            user_id=user_id,
        ):
            if isinstance(event, str):
                if event:
                    result = self._merge_stream_text(result, event)
                continue
            text = self._stream_text(event)
            if text:
                result = self._merge_stream_text(result, text, is_snapshot=event.is_snapshot)
        return result

    @staticmethod
    def _merge_stream_text(current: str, chunk: str, *, is_snapshot: bool = False) -> str:
        if not chunk:
            return current
        if not current:
            return chunk
        if is_snapshot or chunk.startswith(current):
            return chunk
        if len(chunk) > len(current) and current in chunk:
            return chunk
        if current.endswith(chunk):
            return current
        return current + chunk

    @staticmethod
    def _stream_text(event: AgentStreamEvent | str) -> str:
        if isinstance(event, str):
            return event
        return event.text if event.type == "text" else ""

    async def run_stream(
        self,
        *,
        agent_id: str,
        agent_name: str,
        task_text: str,
        session_id: str,
        user_id: str = "demo-user",
    ) -> AsyncIterator[AgentStreamEvent]:
        use_agentscope = self.settings.agent_backend == "agentscope"
        backend = "AgentScope" if use_agentscope else "QwenPaw"
        if not use_agentscope and not self.settings.qwenpaw_enabled:
            metrics.inc("agent.invocations.total", agentId=agent_id, status="not_configured")
            alerts.emit(
                "qwenpaw_unavailable",
                "QwenPaw 未配置，无法调用 Agent",
                severity="critical",
                agentId=agent_id,
                sessionId=session_id,
            )
            raise AppError("未配置 QWENPAW_BASE_URL，无法调用 Agent", status_code=503)

        if is_workbench_protocol_prompt(task_text):
            prompt = task_text
        else:
            prompt = f"【{agent_name}】请完成以下协作节点任务：\n{task_text}"

        has_output = False
        started = time.perf_counter()
        try:
            with bind_context(agentId=agent_id, userId=user_id, sessionId=session_id):
                if use_agentscope:
                    async with aclosing(self._agentscope.stream(prompt=prompt)) as events:
                        async for stream_event in events:
                            has_output = True
                            yield stream_event
                else:
                    async for event in self._qwenpaw.chat_stream(
                        agent_id=agent_id,
                        text=prompt,
                        session_id=session_id,
                        user_id=user_id,
                    ):
                        for stream_event in event.stream_events:
                            has_output = True
                            yield stream_event
        except Exception as exc:
            duration_ms = (time.perf_counter() - started) * 1000
            metrics.inc("agent.invocations.total", agentId=agent_id, status="failed")
            metrics.observe_ms(
                "agent.invocation.duration_ms",
                duration_ms,
                agentId=agent_id,
                status="failed",
            )
            alerts.emit(
                "agentscope_call_failed" if use_agentscope else "qwenpaw_call_failed",
                f"{backend} Agent 调用失败",
                severity="critical",
                agentId=agent_id,
                sessionId=session_id,
                error=str(exc)[:500],
            )
            logger.error(
                "%s 调用失败: %s",
                backend,
                exc,
                extra={"agentId": agent_id, "sessionId": session_id, "durationMs": round(duration_ms, 2)},
            )
            raise

        if not has_output:
            duration_ms = (time.perf_counter() - started) * 1000
            metrics.inc("agent.invocations.total", agentId=agent_id, status="empty")
            metrics.observe_ms(
                "agent.invocation.duration_ms",
                duration_ms,
                agentId=agent_id,
                status="empty",
            )
            alerts.emit(
                "agent_empty_output",
                f"{backend} Agent 未返回任何输出",
                agentId=agent_id,
                sessionId=session_id,
            )
            raise AppError(f"{backend} Agent {agent_id} 未返回任何输出", status_code=502)
        duration_ms = (time.perf_counter() - started) * 1000
        metrics.inc("agent.invocations.total", agentId=agent_id, status="ok")
        metrics.observe_ms(
            "agent.invocation.duration_ms",
            duration_ms,
            agentId=agent_id,
            status="ok",
        )
