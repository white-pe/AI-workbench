"""Manager converter: worker text + context snapshot -> agent_result JSON."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from linli_workbench.core.config import Settings
from linli_workbench.domain.agent_protocol import (
    AgentResult,
    validate_agent_result_v2_semantics,
)
from linli_workbench.domain.workflow_spec import AgentSessionRecord
from linli_workbench.integrations.agent_dispatch import AgentDispatch
from linli_workbench.observability.metrics import alerts, metrics, record_protocol_parse_failure
from linli_workbench.observability.tracing import trace_span
from linli_workbench.services.manager_catalog_service import ManagerCatalogService
from linli_workbench.services.protocol_prompt import CONVERTER_PROMPT_MARKER, MANAGER_CONVERTER_SKILL_NAME
from linli_workbench.services.protocol_retry import (
    ProtocolKind,
    build_retry_suffix,
    max_converter_retries,
    parse_for_kind,
    protocol_parse_error_for_kind,
)

logger = logging.getLogger(__name__)


def build_converter_prompt(context: dict[str, Any]) -> str:
    return (
        f"{CONVERTER_PROMPT_MARKER}\n"
        f"技能：{MANAGER_CONVERTER_SKILL_NAME}\n"
        "输出格式与完成度判定严格按照技能内规定。\n"
        "请将下方 converterContext 转为唯一 agent_result JSON（fenced json）。\n"
        "execution.workerRawText 仅含用户可见正文，不含推理与工具日志；"
        "流程字段以 workflow 上下文与技能规定为准。\n\n"
        "```json\n"
        f"{json.dumps(context, ensure_ascii=False, indent=2)}\n"
        "```\n"
    )


class ManagerConverterService:
    def __init__(self, dispatch: AgentDispatch, settings: Settings) -> None:
        self.dispatch = dispatch
        self.settings = settings
        self._catalog = ManagerCatalogService()

    def resolve_manager_agent_id(self, manager_id: str | None) -> tuple[str | None, str | None, str | None]:
        if not manager_id or not str(manager_id).strip():
            return None, None, "manager_not_configured"
        manager = self._catalog.get_by_id(str(manager_id).strip())
        if manager is None:
            return None, None, "manager_not_configured"
        agent_id = manager.qwenpaw_agent_id or manager.id
        return agent_id, manager.name, None

    @staticmethod
    def _accept_converter_output(last_text: str) -> tuple[AgentResult | None, str | None]:
        parsed = parse_for_kind(ProtocolKind.MANAGER_CONVERTER, last_text)
        if parsed is None or not isinstance(parsed, AgentResult):
            return None, protocol_parse_error_for_kind(ProtocolKind.MANAGER_CONVERTER, last_text)
        semantic_errors = validate_agent_result_v2_semantics(parsed)
        if semantic_errors:
            return None, "；".join(semantic_errors)
        return parsed, None

    async def _run_converter_dispatch(
        self,
        *,
        agent_id: str,
        agent_name: str,
        task_text: str,
        session_id: str,
        user_id: str,
        timeout_seconds: int,
    ) -> tuple[str, bool]:
        """Collect manager output until complete or deadline; returns (text, timed_out)."""
        deadline = time.perf_counter() + timeout_seconds
        last_text = ""
        timed_out = False
        async for event in self.dispatch.run_stream(
            agent_id=agent_id,
            agent_name=agent_name,
            task_text=task_text,
            session_id=session_id,
            user_id=user_id,
        ):
            if time.perf_counter() >= deadline:
                timed_out = True
                break
            if isinstance(event, str):
                if event:
                    last_text = self.dispatch._merge_stream_text(last_text, event)
                continue
            text = self.dispatch._stream_text(event)
            if text:
                last_text = self.dispatch._merge_stream_text(
                    last_text,
                    text,
                    is_snapshot=event.is_snapshot,
                )
        return last_text, timed_out

    async def convert(
        self,
        *,
        context: dict[str, Any],
        session: AgentSessionRecord,
        manager_name: str,
        manager_agent_id: str,
    ) -> tuple[AgentResult | None, str | None, str]:
        """Return (parsed result, error code/message, last raw model text)."""
        workflow = context.get("workflow") if isinstance(context.get("workflow"), dict) else {}
        event_id = str(context.get("eventId") or workflow.get("eventId") or "")
        node_id = str(workflow.get("nodeId") or "")
        base_prompt = build_converter_prompt(context)
        max_attempts = max_converter_retries() + 1
        last_text = ""
        parse_error: str | None = None
        prompt = base_prompt
        async with trace_span(
            "manager.converter",
            eventId=event_id or None,
            nodeId=node_id or None,
            agentId=manager_agent_id,
        ):
            for attempt in range(max_attempts):
                started = time.perf_counter()
                try:
                    last_text, timed_out = await self._run_converter_dispatch(
                        agent_id=manager_agent_id,
                        agent_name=manager_name,
                        task_text=prompt,
                        session_id=session.session_id,
                        user_id=session.user_id,
                        timeout_seconds=self.settings.manager_converter_timeout_seconds,
                    )
                except Exception as exc:
                    metrics.inc("converter.invocations.total", status="failed", nodeId=node_id)
                    alerts.emit(
                        "manager_converter_failed",
                        "Manager Converter 调用失败",
                        eventId=event_id or None,
                        nodeId=node_id or None,
                        agentId=manager_agent_id,
                        error=str(exc)[:500],
                    )
                    logger.warning(
                        "manager_converter dispatch failed: %s",
                        exc,
                        extra={
                            "linli_role": "manager_converter",
                            "event_id": event_id,
                            "node_id": node_id,
                            "attempt": attempt + 1,
                        },
                    )
                    return None, str(exc), last_text

                duration_ms = round((time.perf_counter() - started) * 1000)
                if timed_out:
                    parsed, accept_err = self._accept_converter_output(last_text)
                    if parsed is not None:
                        metrics.inc("converter.invocations.total", status="ok_after_timeout", nodeId=node_id)
                        metrics.observe_ms("converter.duration_ms", duration_ms, status="ok_after_timeout")
                        logger.info(
                            "manager_converter success after timeout with complete output",
                            extra={
                                "linli_role": "manager_converter",
                                "event_id": event_id,
                                "node_id": node_id,
                                "attempt": attempt + 1,
                                "status": parsed.status,
                                "duration_ms": duration_ms,
                            },
                        )
                        return parsed, None, last_text
                    metrics.inc("converter.invocations.total", status="timeout", nodeId=node_id)
                    metrics.observe_ms("converter.duration_ms", duration_ms, status="timeout")
                    alerts.emit(
                        "manager_converter_timeout",
                        "Manager Converter 超时",
                        eventId=event_id or None,
                        nodeId=node_id or None,
                        agentId=manager_agent_id,
                        parseError=(accept_err or "")[:500],
                    )
                    logger.warning(
                        "manager_converter timeout",
                        extra={
                            "linli_role": "manager_converter",
                            "event_id": event_id,
                            "node_id": node_id,
                            "attempt": attempt + 1,
                            "parse_error": (accept_err or "")[:500],
                            "duration_ms": duration_ms,
                        },
                    )
                    return None, "converter_timeout", last_text

                parsed, accept_err = self._accept_converter_output(last_text)
                if parsed is not None:
                    metrics.inc("converter.invocations.total", status="ok", nodeId=node_id)
                    metrics.observe_ms("converter.duration_ms", duration_ms, status="ok")
                    logger.info(
                        "manager_converter success",
                        extra={
                            "linli_role": "manager_converter",
                            "event_id": event_id,
                            "node_id": node_id,
                            "attempt": attempt + 1,
                            "status": parsed.status,
                            "duration_ms": duration_ms,
                        },
                    )
                    return parsed, None, last_text
                parse_error = accept_err
                record_protocol_parse_failure(
                    source="converter",
                    eventId=event_id or None,
                    nodeId=node_id or None,
                    agentId=manager_agent_id,
                    detail=parse_error,
                )
                logger.warning(
                    "manager_converter parse/semantic failed",
                    extra={
                        "linli_role": "manager_converter",
                        "event_id": event_id,
                        "node_id": node_id,
                        "attempt": attempt + 1,
                        "parse_error": (parse_error or "")[:500],
                        "duration_ms": duration_ms,
                    },
                )
                if attempt >= max_converter_retries():
                    alerts.emit(
                        "manager_converter_parse_failed",
                        "Manager Converter 协议解析或语义校验失败",
                        eventId=event_id or None,
                        nodeId=node_id or None,
                        agentId=manager_agent_id,
                        parseError=(parse_error or "")[:500],
                    )
                    break
                prompt = base_prompt + build_retry_suffix(
                    ProtocolKind.MANAGER_CONVERTER, parse_error=parse_error
                )
        return None, parse_error or "未找到合法 agent_result JSON", last_text
