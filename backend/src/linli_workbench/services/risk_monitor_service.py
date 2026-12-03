from __future__ import annotations

import json
import re
import time
from typing import Any
from uuid import uuid4

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError
from linli_workbench.domain.agent_stream import AgentStreamEvent
from linli_workbench.domain.risk_monitoring import (
    RiskAssessmentPayload,
    RiskAssessmentRecord,
    RiskCheckStage,
    RiskFinding,
    RiskMonitorMode,
    is_risk_stage_enabled,
    try_parse_risk_assessment,
)
from linli_workbench.domain.workflow_spec import AgentSessionRecord, AuditLogRecord
from linli_workbench.integrations.agent_dispatch import AgentDispatch
from linli_workbench.observability.metrics import alerts, metrics, record_protocol_parse_failure
from linli_workbench.observability.tracing import trace_span
from linli_workbench.services.protocol_retry import (
    MAX_PROTOCOL_RETRIES,
    ProtocolKind,
    build_retry_suffix,
    parse_for_kind,
    protocol_parse_error_for_kind,
)
from linli_workbench.persistence.memory_store import get_store, now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.realtime.connection_manager import get_ws_manager
from linli_workbench.schemas.agent import AgentCatalogItem
from linli_workbench.services.agent_catalog_service import AgentCatalogService
from linli_workbench.services.workflow_projection_service import WorkflowProjectionService


class RiskMonitorService:
    STAGE_LABELS = {
        "task_submission": "任务提交审查",
        "planning_review": "规划确认前审查",
        "pre_node_execution": "节点执行前审查",
        "post_node_execution": "节点输出审查",
        "execution_retry": "重试前审查",
        "workflow_exception": "异常审查",
        "final_review": "总结前最终复核",
    }

    def __init__(self) -> None:
        self.settings = get_settings()
        self.store = get_store()
        self.ws = get_ws_manager()
        self.catalog = AgentCatalogService()
        self.dispatch = AgentDispatch()
        self.projection = WorkflowProjectionService()

    def split_selected_agents(
        self,
        agents: list[AgentCatalogItem],
        *,
        auto_attach_default: bool = False,
    ) -> tuple[list[AgentCatalogItem], AgentCatalogItem | None]:
        monitor = self._find_monitor(agents)
        if monitor is None and auto_attach_default:
            monitor = self._find_monitor(self.catalog.list_agents())
            if monitor is None:
                raise AppError(
                    "默认风险监控专员不可用，请同步数字员工目录或检查 RISK_MONITOR_AGENT_ID",
                    status_code=422,
                )
        if monitor is None:
            return agents, None
        return [item for item in agents if item.id != monitor.id], monitor

    def strip_monitor_agents(self, agents: list[AgentCatalogItem]) -> list[AgentCatalogItem]:
        monitor = self._find_monitor(agents)
        if monitor is None:
            return list(agents)
        return [item for item in agents if item.id != monitor.id]

    def resolve_event_agents(
        self,
        selected_agents: list[AgentCatalogItem],
        *,
        risk_monitor_mode: RiskMonitorMode = "strict",
    ) -> tuple[list[AgentCatalogItem], list[AgentCatalogItem], AgentCatalogItem | None]:
        if risk_monitor_mode == "off":
            business_agents = self.strip_monitor_agents(selected_agents)
            return business_agents, business_agents, None
        business_agents, monitor_agent = self.split_selected_agents(
            selected_agents,
            auto_attach_default=True,
        )
        event_agents = list(selected_agents)
        if monitor_agent is not None and all(item.id != monitor_agent.id for item in event_agents):
            event_agents.append(monitor_agent)
        return business_agents, event_agents, monitor_agent

    def _find_monitor(self, agents: list[AgentCatalogItem]) -> AgentCatalogItem | None:
        configured = (self.settings.risk_monitor_agent_id or "").strip()
        if configured:
            monitor = next(
                (
                    item
                    for item in agents
                    if configured in (item.id, item.qwenpaw_agent_id)
                ),
                None,
            )
            if monitor is not None:
                return monitor
        return next((item for item in agents if self._looks_like_monitor(item)), None)

    def resolve_monitor(self, record: EventRecord) -> AgentCatalogItem | None:
        if record.risk_monitor_agent_id:
            for item in self.catalog.list_agents():
                if record.risk_monitor_agent_id in (item.id, item.qwenpaw_agent_id):
                    return item
        selected = [
            agent
            for agent_id in record.candidate_agent_ids
            if (agent := self.catalog.get_by_id(agent_id)) is not None
        ]
        business, monitor = self.split_selected_agents(selected)
        if monitor is not None:
            record.risk_monitor_agent_id = monitor.id
            record.candidate_agent_ids = [agent.id for agent in business]
        return monitor

    async def assess(
        self,
        record: EventRecord,
        *,
        stage: RiskCheckStage,
        target: dict[str, Any],
        context: dict[str, Any],
        node_id: str | None = None,
    ) -> RiskAssessmentRecord | None:
        mode: RiskMonitorMode = record.risk_monitor_mode or "strict"
        if not is_risk_stage_enabled(mode, stage):
            return None
        monitor = self.resolve_monitor(record)
        if monitor is None:
            return None
        monitor_agent_id = monitor.qwenpaw_agent_id or monitor.id
        event_id = record.summary.id
        self.store.bind_task_record(event_id, record)
        session = self._resolve_session(record, monitor_agent_id)
        base_prompt = self._prompt(stage, target, context)
        assessment_id = f"risk-{uuid4().hex[:10]}"
        message_id = f"msg-{assessment_id}"
        await self.projection.stream_started(
            event_id,
            message_id=message_id,
            actor_name=monitor.name,
            actor_role="风险监控",
            actor_type="agent",
            node_id=f"risk:{stage}",
            agent_id=monitor_agent_id,
            summary=f"风险监控正在审查：{self.STAGE_LABELS.get(stage, stage)}…",
            status_label="审查中",
        )
        try:
            raw_text = await self._run_risk_monitor_stream(
                event_id,
                message_id=message_id,
                monitor=monitor,
                monitor_agent_id=monitor_agent_id,
                base_prompt=base_prompt,
                session=session,
                stage=stage,
            )
        except Exception as exc:
            await self.projection.stream_completed(
                event_id,
                message_id=message_id,
                final_summary=f"风险监控审查失败：{exc}",
                failed=True,
                status_label="审查失败",
            )
            raise
        payload = try_parse_risk_assessment(raw_text) or self._invalid_response_payload(stage)

        assessment = RiskAssessmentRecord(
            **self._sanitized_payload(payload).model_dump(),
            id=assessment_id,
            stage=stage,
            target=self._safe_target(target),
            monitorAgentId=monitor_agent_id,
            createdAt=now_datetime(),
        )
        changed_pending: list[dict] = []
        if not assessment.shouldBlock:
            for action in record.pending_human_actions:
                if (
                    action.get("source") == "risk_monitor"
                    and action.get("riskStage") == stage
                    and not action.get("resolved")
                ):
                    action["resolved"] = True
                    action["resolutionText"] = "经新一轮风险检查，阻断已解除。"
                    action["resolvedAt"] = assessment.createdAt
                    changed_pending.append(action)
        record.risk_assessments.append(assessment)
        await self.store.append_audit_entry_async(
            record.summary.id,
            record,
            AuditLogRecord(
                action="risk.assessed",
                at=assessment.createdAt,
                actor=monitor_agent_id,
                payload={
                    "assessment_id": assessment.id,
                    "stage": stage,
                    "level": assessment.overallRiskLevel,
                    "should_block": assessment.shouldBlock,
                    "node_id": node_id,
                },
            ),
        )
        if changed_pending:
            for action in changed_pending:
                await self.store.resolve_pending_action_async(
                    record.summary.id, record, action
                )
        new_blocking: list[dict] = []
        if assessment.shouldBlock:
            blocking = self._blocking_action(assessment, monitor_agent_id, node_id)
            record.pending_human_actions.append(blocking)
            new_blocking.append(blocking)
        await self.store.persist_risk_assessment_async(
            record.summary.id, record, pending_actions=new_blocking or None
        )
        await self.ws.broadcast(
            record.summary.id,
            "risk_assessment.created",
            assessment.model_dump(),
        )
        if assessment.shouldBlock:
            await self.ws.broadcast(
                record.summary.id,
                "pending_actions.updated",
                {
                    "eventId": record.summary.id,
                    "pendingHumanActions": list(record.pending_human_actions),
                },
            )
        final_text = self._audit_text(assessment)
        await self.projection.stream_completed(
            event_id,
            message_id=message_id,
            final_summary=final_text,
            status="pending" if assessment.shouldBlock else "done",
            status_label="待处置" if assessment.shouldBlock else "已完成",
            display_text=final_text,
            protocol_payload=assessment.model_dump(),
            protocol_parse_status="parsed",
        )
        return assessment

    def _audit_text(self, assessment: RiskAssessmentRecord) -> str:
        stage_label = self.STAGE_LABELS.get(assessment.stage, assessment.stage)
        conclusion = "已阻断，等待处理" if assessment.shouldBlock else "检查通过"
        return f"{stage_label}：{conclusion}。{assessment.summary}"

    async def _run_risk_monitor_stream(
        self,
        event_id: str,
        *,
        message_id: str,
        monitor: AgentCatalogItem,
        monitor_agent_id: str,
        base_prompt: str,
        session: AgentSessionRecord,
        stage: RiskCheckStage,
    ) -> str:
        prompt = base_prompt
        raw_text = ""
        async with trace_span(
            "risk.assess",
            eventId=event_id,
            nodeId=f"risk:{stage}",
            agentId=monitor_agent_id,
        ):
            started = time.perf_counter()
            for attempt in range(MAX_PROTOCOL_RETRIES + 1):
                await self.projection.stream_delta(
                    event_id,
                    message_id=message_id,
                    event=AgentStreamEvent(
                        type="status",
                        title="风险审查",
                        delta=f"正在检查：{self.STAGE_LABELS.get(stage, stage)}",
                        status="running",
                        raw={"attempt": attempt + 1},
                    ),
                )
                raw_text = await self._collect_risk_monitor_stream(
                    event_id,
                    message_id=message_id,
                    monitor=monitor,
                    monitor_agent_id=monitor_agent_id,
                    task_text=prompt,
                    session=session,
                )
                if parse_for_kind(ProtocolKind.RISK_ASSESSMENT, raw_text) is not None:
                    duration_ms = (time.perf_counter() - started) * 1000
                    metrics.inc("risk.assessments.total", stage=stage, status="ok")
                    metrics.observe_ms("risk.assessment.duration_ms", duration_ms, stage=stage, status="ok")
                    await self.projection.stream_delta(
                        event_id,
                        message_id=message_id,
                        event=AgentStreamEvent(
                            type="status",
                            title="风险审查",
                            delta="已收到风控结论，正在生成审查记录。",
                            status="done",
                            raw={"attempt": attempt + 1},
                        ),
                    )
                    return raw_text

                parse_error = protocol_parse_error_for_kind(
                    ProtocolKind.RISK_ASSESSMENT, raw_text
                )
                record_protocol_parse_failure(
                    source="risk_monitor",
                    eventId=event_id,
                    stage=stage,
                    agentId=monitor_agent_id,
                    detail=parse_error,
                )
                if attempt >= MAX_PROTOCOL_RETRIES:
                    duration_ms = (time.perf_counter() - started) * 1000
                    metrics.inc("risk.assessments.total", stage=stage, status="parse_failed")
                    metrics.observe_ms(
                        "risk.assessment.duration_ms",
                        duration_ms,
                        stage=stage,
                        status="parse_failed",
                    )
                    alerts.emit(
                        "risk_monitor_parse_failed",
                        "风险监控协议解析失败",
                        eventId=event_id,
                        stage=stage,
                        agentId=monitor_agent_id,
                        parseError=(parse_error or "")[:500],
                    )
                    record = await self.store.require_async(event_id)
                    await self.store.append_audit_entry_async(
                        event_id,
                        record,
                        AuditLogRecord(
                            action="risk_monitor.protocol_parse_failed",
                            at=now_datetime(),
                            payload={
                                "stage": stage,
                                "parseError": (parse_error or "")[:500],
                            },
                        ),
                    )
                    return raw_text
                await self.projection.emit_protocol_retry_boundary(
                    event_id,
                    message_id,
                    attempt=attempt + 1,
                    max_attempts=MAX_PROTOCOL_RETRIES + 1,
                )
                prompt = base_prompt + build_retry_suffix(
                    ProtocolKind.RISK_ASSESSMENT, parse_error=parse_error
                )
        return raw_text

    async def _collect_risk_monitor_stream(
        self,
        event_id: str,
        *,
        message_id: str,
        monitor: AgentCatalogItem,
        monitor_agent_id: str,
        task_text: str,
        session: AgentSessionRecord,
    ) -> str:
        text_buf = ""
        async for result in self.dispatch.run_stream(
            agent_id=monitor_agent_id,
            agent_name=monitor.name,
            task_text=task_text,
            session_id=session.session_id,
            user_id=session.user_id,
        ):
            event = (
                result
                if isinstance(result, AgentStreamEvent)
                else AgentStreamEvent(type="text", delta=result, status="running")
            )
            text = event.text
            if event.type == "text" and text:
                text_buf = self.dispatch._merge_stream_text(
                    text_buf,
                    text,
                    is_snapshot=event.is_snapshot,
                )
            await self.projection.stream_delta(
                event_id,
                message_id=message_id,
                event=event,
                node_id=None,
            )
        return text_buf

    @staticmethod
    def has_unresolved_block(record: EventRecord, *stages: RiskCheckStage) -> bool:
        wanted = set(stages)
        return any(
            action.get("source") == "risk_monitor"
            and not action.get("resolved")
            and (not wanted or action.get("riskStage") in wanted)
            for action in record.pending_human_actions
        )

    @staticmethod
    def _looks_like_monitor(agent: AgentCatalogItem) -> bool:
        haystack = " ".join(
            filter(
                None,
                [agent.id, agent.qwenpaw_agent_id, agent.name, agent.role, agent.tag],
            )
        ).lower()
        return "风险监控" in haystack or "risk_monitor" in haystack or "risk-monitor" in haystack

    def _resolve_session(self, record: EventRecord, monitor_agent_id: str) -> AgentSessionRecord:
        now = now_datetime()
        existing = record.agent_sessions.get(monitor_agent_id)
        if existing is not None:
            existing.updated_at = now
            return existing
        session = AgentSessionRecord(
            agent_id=monitor_agent_id,
            session_id=f"linli:{record.summary.id}:{monitor_agent_id}",
            user_id="demo-user",
            channel=self.settings.qwenpaw_default_channel,
            created_at=now,
            updated_at=now,
        )
        record.agent_sessions[monitor_agent_id] = session
        return session

    @staticmethod
    def _prompt(stage: RiskCheckStage, target: dict[str, Any], context: dict[str, Any]) -> str:
        envelope = {"stage": stage, "target": target, "context": context}
        return (
            "【麟鲤工作台风险监控协议】你是旁路风险监控 Agent，不执行业务任务。"
            "请检查违禁内容、骗取敏感信息、流程风险与系统风险。"
            "证据必须脱敏；只输出一个 JSON 对象，type=risk_assessment，字段包含 "
            "overallRiskLevel(none|low|medium|high|critical)、shouldBlock、summary、"
            "findings、requiredHumanActions、checkedScopes。high/critical 必须阻断。\n"
            "```json\n"
            + json.dumps(envelope, ensure_ascii=False, separators=(",", ":"))
            + "\n```"
        )

    @staticmethod
    def _safe_target(target: dict[str, Any]) -> dict[str, Any]:
        return {
            key: value
            for key, value in target.items()
            if key in {"kind", "messageId", "workflowId", "version", "nodeId", "runId"}
        }

    def _sanitized_payload(self, payload: RiskAssessmentPayload) -> RiskAssessmentPayload:
        data = payload.model_dump()
        data["summary"] = self._redact_text(data.get("summary", ""))
        for finding in data.get("findings", []):
            for field in ("evidence", "reason", "recommendedAction", "target"):
                finding[field] = self._redact_text(str(finding.get(field, "")))
        for action in data.get("requiredHumanActions", []):
            action["description"] = self._redact_text(str(action.get("description", "")))
        return RiskAssessmentPayload.model_validate(data)

    @staticmethod
    def _redact_text(text: str) -> str:
        result = re.sub(
            r"(?i)\b(api[_ -]?key|token|password|passwd|secret|验证码)\b\s*[:=：]?\s*\S+",
            r"\1=[REDACTED]",
            text,
        )
        result = re.sub(r"\b1[3-9]\d{9}\b", lambda m: m.group(0)[:3] + "****" + m.group(0)[-4:], result)
        result = re.sub(r"\b\d{16,19}\b", "[REDACTED]", result)
        return result

    @staticmethod
    def _invalid_response_payload(stage: RiskCheckStage) -> RiskAssessmentPayload:
        return RiskAssessmentPayload(
            overallRiskLevel="medium",
            summary=f"风险监控在 {stage} 阶段未返回可解析结果，建议人工核验。",
            findings=[
                RiskFinding(
                    riskType="system_risk",
                    subType="monitor_protocol_invalid",
                    riskLevel="medium",
                    target=stage,
                    evidence="监控响应不符合 risk_assessment 协议。",
                    reason="无法确认本阶段风险检查是否完整。",
                    recommendedAction="人工复核当前阶段材料并检查风险 Agent 配置。",
                )
            ],
            checkedScopes=["system_risk"],
        )

    @staticmethod
    def _blocking_action(
        assessment: RiskAssessmentRecord, monitor_agent_id: str, node_id: str | None
    ) -> dict[str, Any]:
        return {
            "id": f"ha-{uuid4().hex[:8]}",
            "nodeId": node_id or "manager",
            "agentId": monitor_agent_id,
            "status": "BLOCKED",
            "summary": assessment.summary,
            "questions": [
                {
                    "field": "风险处置",
                    "reason": assessment.summary,
                    "options": ["修订后重试", "终止流程"],
                    "required": True,
                }
            ],
            "handoff": {"requestedStateAction": "wait_for_human", "notes": assessment.id},
            "actionType": "review",
            "availableActions": ["resolve", "cancel_execution", "replan"],
            "source": "risk_monitor",
            "riskAssessmentId": assessment.id,
            "riskStage": assessment.stage,
            "resolved": False,
            "resolutionText": None,
            "resolutionFiles": [],
            "resolvedAt": None,
            "createdAt": assessment.createdAt,
        }
