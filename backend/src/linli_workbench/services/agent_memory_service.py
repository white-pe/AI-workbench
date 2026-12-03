from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import bindparam, text

from linli_workbench.core.config import get_settings
from linli_workbench.domain.workflow_spec import WorkflowNode, WorkflowSpec
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.db.models import AGENT_MEMORIES_TABLE
from linli_workbench.persistence.records import EventRecord

logger = logging.getLogger(__name__)

_MAX_TASK_TEXT = 2000
_MAX_MEMORY_SUMMARY = 2000
_MAX_USAGE_HINT = 2000
_REUSE_SIMILARITY_THRESHOLD = 0.28
_MERGE_SIMILARITY_THRESHOLD = 0.35


class AgentMemoryService:
    """Persist reusable per-agent experience from successful node executions."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def memories_for_node(
        self,
        *,
        agent_id: str,
        node: WorkflowNode,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        if not self.settings.database_url:
            return []

        task_text = self._task_text(node)
        signature = self.task_signature(task_text)
        try:
            session_factory = get_async_session_factory()
            async with session_factory() as session:
                result = await session.execute(
                    text(
                        f"""
                        SELECT id, task_signature, task_text, memory_summary,
                               usage_hint, success_count, last_event_id, last_node_id,
                               payload, updated_at
                        FROM {AGENT_MEMORIES_TABLE}
                        WHERE agent_id = :agent_id
                          AND status = 'active'
                          AND JSON_UNQUOTE(JSON_EXTRACT(payload, '$.learnedRole')) = 'worker'
                        ORDER BY
                          CASE WHEN task_signature = :signature THEN 0 ELSE 1 END,
                          success_count DESC,
                          updated_at DESC
                        LIMIT 12
                        """
                    ),
                    {"agent_id": agent_id, "signature": signature},
                )
                rows = result.mappings().all()
        except Exception as exc:
            logger.warning("agent memory lookup failed for %s: %s", agent_id, exc)
            return []

        scored: list[tuple[float, dict[str, Any]]] = []
        for row in rows:
            row_dict = dict(row)
            exact = row_dict.get("task_signature") == signature
            similarity = (
                1.0
                if exact
                else self._similarity(task_text, str(row_dict.get("task_text") or ""))
            )
            if exact or similarity >= _REUSE_SIMILARITY_THRESHOLD:
                candidate = self._memory_candidate(
                    row_dict,
                    similarity=similarity,
                    summary_limit=600,
                    hint_limit=600,
                )
                scored.append(
                    (
                        float(candidate["score"]),
                        candidate,
                    )
                )

        scored.sort(
            key=lambda item: (
                item[0],
                item[1]["successCount"] + item[1]["reuseAcceptedCount"],
            ),
            reverse=True,
        )
        return [item for _score, item in scored[:limit]]

    async def remember_accepted_event(self, record: EventRecord) -> int:
        """Learn only after the user accepts the whole event."""
        if not self.settings.database_url or record.workflow_spec is None:
            return 0
        run = record.workflow_runs[-1] if record.workflow_runs else None
        if run is None or run.status != "completed":
            return 0

        learned = 0
        nodes_by_id = {node.id: node for node in record.workflow_spec.nodes}
        for node_id, result in run.node_results.items():
            node = nodes_by_id.get(node_id)
            if node is None or node.kind != "agent" or not node.agent_id:
                continue
            if result.status.lower() != "ok":
                continue
            await self.remember_accepted_node(
                record=record,
                node=node,
                worker_text=result.rawText or "",
            )
            learned += 1
        return learned

    async def manager_memories_for_task(
        self,
        *,
        manager_agent_id: str,
        task_text: str,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        if not self.settings.database_url:
            return []
        signature = self.task_signature(task_text)
        try:
            session_factory = get_async_session_factory()
            async with session_factory() as session:
                result = await session.execute(
                    text(
                        f"""
                        SELECT id, task_signature, task_text, memory_summary,
                               usage_hint, success_count, last_event_id, last_node_id,
                               payload, updated_at
                        FROM {AGENT_MEMORIES_TABLE}
                        WHERE agent_id = :manager_agent_id
                          AND status = 'active'
                          AND JSON_UNQUOTE(JSON_EXTRACT(payload, '$.learnedRole')) = 'manager'
                        ORDER BY
                          CASE WHEN task_signature = :signature THEN 0 ELSE 1 END,
                          success_count DESC,
                          updated_at DESC
                        LIMIT 12
                        """
                    ),
                    {"manager_agent_id": manager_agent_id, "signature": signature},
                )
                rows = result.mappings().all()
        except Exception as exc:
            logger.warning("manager memory lookup failed for %s: %s", manager_agent_id, exc)
            return []

        scored: list[tuple[float, dict[str, Any]]] = []
        for row in rows:
            row_dict = dict(row)
            exact = row_dict.get("task_signature") == signature
            similarity = (
                1.0
                if exact
                else self._similarity(task_text, str(row_dict.get("task_text") or ""))
            )
            if exact or similarity >= _REUSE_SIMILARITY_THRESHOLD:
                candidate = self._memory_candidate(
                    row_dict,
                    similarity=similarity,
                    summary_limit=1200,
                    hint_limit=800,
                )
                scored.append(
                    (
                        float(candidate["score"]),
                        candidate,
                    )
                )
        scored.sort(
            key=lambda item: (
                item[0],
                item[1]["successCount"] + item[1]["reuseAcceptedCount"],
            ),
            reverse=True,
        )
        return [item for _score, item in scored[:limit]]

    async def reinforce_accepted_reused_memories(self, record: EventRecord) -> int:
        """Reward memories that were reused in a session later accepted by the user."""
        if not self.settings.database_url:
            return 0

        memory_ids: list[str] = []
        for log in record.audit_logs:
            if log.action not in {"manager.memory_matched", "agent.memory_matched"}:
                continue
            for memory_id in log.payload.get("memoryIds") or []:
                if isinstance(memory_id, str) and memory_id and memory_id not in memory_ids:
                    memory_ids.append(memory_id)
        if not memory_ids:
            return 0

        try:
            session_factory = get_async_session_factory()
            async with session_factory() as session:
                async with session.begin():
                    result = await session.execute(
                        text(
                            f"""
                            UPDATE {AGENT_MEMORIES_TABLE}
                            SET payload = JSON_SET(
                                  COALESCE(payload, JSON_OBJECT()),
                                  '$.reuseAcceptedCount',
                                  COALESCE(
                                    CAST(
                                      JSON_UNQUOTE(JSON_EXTRACT(payload, '$.reuseAcceptedCount'))
                                      AS UNSIGNED
                                    ),
                                    0
                                  ) + 1,
                                  '$.lastAcceptedReuseEventId',
                                  :event_id,
                                  '$.lastAcceptedReuseAt',
                                  :accepted_at
                                ),
                                updated_at = CURRENT_TIMESTAMP(3)
                            WHERE id IN :memory_ids
                              AND status = 'active'
                            """
                        ).bindparams(bindparam("memory_ids", expanding=True)),
                        {
                            "event_id": record.summary.id,
                            "accepted_at": datetime.now(timezone.utc).isoformat(),
                            "memory_ids": memory_ids,
                        },
                    )
                    return int(result.rowcount or 0)
        except Exception as exc:
            logger.warning("agent memory reinforce failed for %s: %s", record.summary.id, exc)
            return 0

    async def remember_accepted_manager_plan(
        self,
        record: EventRecord,
        *,
        manager_agent_id: str,
        task_text: str,
    ) -> None:
        if not self.settings.database_url or record.workflow_spec is None:
            return
        signature = self.task_signature(task_text)
        target_signature = await self._signature_for_write(
            agent_id=manager_agent_id,
            task_text=task_text,
            signature=signature,
            learned_role="manager",
        )
        summary = self._build_manager_memory_summary(record.workflow_spec)
        usage_hint = self._build_manager_usage_hint(record.workflow_spec)
        payload = {
            "learnedRole": "manager",
            "acceptedEventId": record.summary.id,
            "learnedAfter": "event.accepted",
            "workflowSpecVersion": record.workflow_spec.version,
            "nodeCount": len(record.workflow_spec.nodes),
            "edgeCount": len(record.workflow_spec.edges),
        }
        try:
            session_factory = get_async_session_factory()
            async with session_factory() as session:
                async with session.begin():
                    await session.execute(
                        text(
                            f"""
                            INSERT INTO {AGENT_MEMORIES_TABLE}
                            (id, agent_id, agent_name, task_signature, task_text,
                             memory_summary, usage_hint, success_count, last_event_id,
                             last_node_id, status, payload)
                            VALUES
                            (:id, :agent_id, :agent_name, :task_signature, :task_text,
                             :memory_summary, :usage_hint, 1, :last_event_id,
                             'manager', 'active', :payload)
                            ON DUPLICATE KEY UPDATE
                              agent_name = VALUES(agent_name),
                              task_text = VALUES(task_text),
                              memory_summary = VALUES(memory_summary),
                              usage_hint = VALUES(usage_hint),
                              success_count = success_count + 1,
                              last_event_id = VALUES(last_event_id),
                              last_node_id = 'manager',
                              status = 'active',
                              payload = VALUES(payload),
                              updated_at = CURRENT_TIMESTAMP(3)
                            """
                        ),
                        {
                            "id": f"mem-{uuid4().hex[:20]}",
                            "agent_id": manager_agent_id,
                            "agent_name": record.manager_id or "Manager",
                            "task_signature": target_signature,
                            "task_text": self._clip(task_text, _MAX_TASK_TEXT),
                            "memory_summary": summary,
                            "usage_hint": usage_hint,
                            "last_event_id": record.summary.id,
                            "payload": json.dumps(payload, ensure_ascii=False),
                        },
                    )
        except Exception as exc:
            logger.warning("manager memory write failed for %s: %s", manager_agent_id, exc)

    async def remember_accepted_node(
        self,
        *,
        record: EventRecord,
        node: WorkflowNode,
        worker_text: str,
    ) -> None:
        if not self.settings.database_url or not node.agent_id:
            return

        task_text = self._task_text(node)
        signature = self.task_signature(task_text)
        target_signature = await self._signature_for_write(
            agent_id=node.agent_id,
            task_text=task_text,
            signature=signature,
        )
        summary = self._build_memory_summary(node, worker_text)
        usage_hint = self._build_usage_hint(worker_text)
        payload = {
            "learnedRole": "worker",
            "nodeTitle": node.title,
            "acceptedEventId": record.summary.id,
            "learnedAfter": "event.accepted",
        }

        try:
            session_factory = get_async_session_factory()
            async with session_factory() as session:
                async with session.begin():
                    await session.execute(
                        text(
                            f"""
                            INSERT INTO {AGENT_MEMORIES_TABLE}
                            (id, agent_id, agent_name, task_signature, task_text,
                             memory_summary, usage_hint, success_count, last_event_id,
                             last_node_id, status, payload)
                            VALUES
                            (:id, :agent_id, :agent_name, :task_signature, :task_text,
                             :memory_summary, :usage_hint, 1, :last_event_id,
                             :last_node_id, 'active', :payload)
                            ON DUPLICATE KEY UPDATE
                              agent_name = VALUES(agent_name),
                              task_text = VALUES(task_text),
                              memory_summary = VALUES(memory_summary),
                              usage_hint = VALUES(usage_hint),
                              success_count = success_count + 1,
                              last_event_id = VALUES(last_event_id),
                              last_node_id = VALUES(last_node_id),
                              status = 'active',
                              payload = VALUES(payload),
                              updated_at = CURRENT_TIMESTAMP(3)
                            """
                        ),
                        {
                            "id": f"mem-{uuid4().hex[:20]}",
                            "agent_id": node.agent_id,
                            "agent_name": node.agent_name or "",
                            "task_signature": target_signature,
                            "task_text": self._clip(task_text, _MAX_TASK_TEXT),
                            "memory_summary": summary,
                            "usage_hint": usage_hint,
                            "last_event_id": record.summary.id,
                            "last_node_id": node.id,
                            "payload": json.dumps(payload, ensure_ascii=False),
                        },
                    )
        except Exception as exc:
            logger.warning(
                "agent memory write failed for %s/%s: %s",
                node.agent_id,
                node.id,
                exc,
            )

    async def _signature_for_write(
        self,
        *,
        agent_id: str,
        task_text: str,
        signature: str,
        learned_role: str = "worker",
    ) -> str:
        try:
            session_factory = get_async_session_factory()
            async with session_factory() as session:
                result = await session.execute(
                    text(
                        f"""
                        SELECT task_signature, task_text
                        FROM {AGENT_MEMORIES_TABLE}
                        WHERE agent_id = :agent_id
                          AND status = 'active'
                          AND JSON_UNQUOTE(JSON_EXTRACT(payload, '$.learnedRole')) = :learned_role
                        ORDER BY
                          CASE WHEN task_signature = :signature THEN 0 ELSE 1 END,
                          success_count DESC,
                          updated_at DESC
                        LIMIT 20
                        """
                    ),
                    {"agent_id": agent_id, "signature": signature, "learned_role": learned_role},
                )
                rows = result.mappings().all()
        except Exception as exc:
            logger.warning("agent memory merge lookup failed for %s: %s", agent_id, exc)
            return signature

        best_signature = signature
        best_score = 0.0
        for row in rows:
            row_signature = str(row.get("task_signature") or "")
            if row_signature == signature:
                return signature
            score = self._similarity(task_text, str(row.get("task_text") or ""))
            if score > best_score:
                best_score = score
                best_signature = row_signature

        if best_signature and best_score >= _MERGE_SIMILARITY_THRESHOLD:
            return best_signature
        return signature

    @classmethod
    def task_signature(cls, task_text: str) -> str:
        normalized = cls._normalize_task(task_text)
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    @staticmethod
    def _task_text(node: WorkflowNode) -> str:
        parts = [node.title or "", node.description or ""]
        if node.inputs:
            parts.append(f"inputs={json.dumps(node.inputs, ensure_ascii=False, sort_keys=True)}")
        if node.outputs:
            parts.append(f"outputs={json.dumps(node.outputs, ensure_ascii=False, sort_keys=True)}")
        return "\n".join(part for part in parts if part).strip()

    @staticmethod
    def _build_memory_summary(node: WorkflowNode, worker_text: str) -> str:
        steps = AgentMemoryService._extract_reusable_steps(worker_text)
        chunks = [
            f"问题：{(node.title or '').strip()}",
        ]
        description = (node.description or "").strip()
        if description:
            chunks.append(f"任务边界：{AgentMemoryService._clip(description, 500)}")
        if steps:
            chunks.append("可复用执行步骤：")
            chunks.extend(f"{index}. {step}" for index, step in enumerate(steps, start=1))
        else:
            chunks.append("可复用执行步骤：先确认当前节点目标与输入，按节点说明获取/处理信息，再整理为用户可验收的交付物。")
        return AgentMemoryService._clip("\n".join(chunks), _MAX_MEMORY_SUMMARY)

    @staticmethod
    def _build_usage_hint(worker_text: str) -> str:
        hints = [
            "该经验来自用户已验收会话。遇到同类任务时，只复用问题拆解和执行步骤；不要复用历史事件中的具体数据、结论、名单、数值或文件名。",
            "如当前上下文、附件、日期、业务数据或用户说明与历史经验冲突，以当前任务为准。",
        ]
        if AgentMemoryService._extract_reusable_steps(worker_text):
            hints.append("优先按历史步骤执行，但每次都重新获取当前数据并重新校验结果。")
        return AgentMemoryService._clip("\n".join(hints), _MAX_USAGE_HINT)

    @staticmethod
    def _build_manager_memory_summary(spec: WorkflowSpec) -> str:
        lines = ["编排骨架："]
        for index, node in enumerate(spec.nodes, start=1):
            if node.kind == "control":
                lines.append(f"{index}. 控制节点：{node.title}（nodeId={node.id}）")
                continue
            human_review = "，需人工复核" if node.requires_human_review else ""
            lines.append(
                f"{index}. {node.title} -> workerId={node.agent_id or ''}，workerName={node.agent_name}{human_review}"
            )
            if node.description:
                lines.append(f"   任务边界：{AgentMemoryService._clip(node.description, 220)}")
        if spec.edges:
            lines.append("节点关系：")
            for edge in spec.edges:
                condition = f"，条件={edge.condition}" if edge.condition else ""
                lines.append(f"- {edge.from_node} -> {edge.to}（{edge.kind}{condition}）")
        if spec.security.review_points or spec.security.required_agents:
            lines.append("风控/复核约束：")
            if spec.security.review_points:
                lines.append(f"- reviewPoints={', '.join(spec.security.review_points)}")
            if spec.security.required_agents:
                lines.append(f"- requiredAgents={', '.join(spec.security.required_agents)}")
        return AgentMemoryService._clip("\n".join(lines), _MAX_MEMORY_SUMMARY)

    @staticmethod
    def _build_manager_usage_hint(spec: WorkflowSpec) -> str:
        worker_ids = [
            node.agent_id
            for node in spec.nodes
            if node.kind == "agent" and node.agent_id
        ]
        hints = [
            "该经验来自用户已验收会话。遇到相似任务时，优先复用编排步骤和 worker 分配思路。",
            "只能使用本轮 candidateAgents 中存在的 worker id；历史 worker 不可用时，选择角色/能力最接近的候选员工。",
            "不要复用历史事件的具体执行结果；只复用流程结构、节点职责、依赖关系和人工复核点。",
        ]
        if worker_ids:
            hints.append(f"历史 worker 分配顺序：{', '.join(worker_ids)}。")
        return AgentMemoryService._clip("\n".join(hints), _MAX_USAGE_HINT)

    @staticmethod
    def _extract_reusable_steps(worker_text: str) -> list[str]:
        text_value = (worker_text or "").strip()
        if not text_value:
            return []
        step_keywords = (
            "打开",
            "访问",
            "调用",
            "查询",
            "读取",
            "获取",
            "提取",
            "整理",
            "分析",
            "校验",
            "生成",
            "保存",
            "写入",
            "发送",
            "输出",
        )
        result_markers = (
            "top ",
            "top",
            "热度",
            "摘要：",
            "获取结果",
            "结果摘要",
            "交付物",
            "任务状态",
            "下一步",
            "完成",
            "成功",
            "handoff",
            "```",
        )
        steps: list[str] = []
        for raw_line in text_value.splitlines():
            line = raw_line.strip()
            line = re.sub(r"^[#>\-*•\d.\s✅📊📁📸]+", "", line).strip()
            if not line or len(line) > 120:
                continue
            lowered = line.lower()
            if any(marker in lowered for marker in result_markers):
                continue
            if not any(keyword in line for keyword in step_keywords):
                continue
            if line in steps:
                continue
            steps.append(line)
            if len(steps) >= 8:
                break
        return steps

    @staticmethod
    def _normalize_task(value: str) -> str:
        text_value = value.lower()
        text_value = re.sub(r"\s+", " ", text_value)
        text_value = re.sub(r"[，。！？；：、,.!?;:|/\\()\[\]{}\"'`~@#$%^&*_+=-]+", " ", text_value)
        return text_value.strip()

    @classmethod
    def _similarity(cls, left: str, right: str) -> float:
        left_tokens = cls._token_set(left)
        right_tokens = cls._token_set(right)
        if not left_tokens or not right_tokens:
            return 0.0
        overlap = len(left_tokens & right_tokens)
        broad_overlap = overlap / max(len(left_tokens), len(right_tokens))
        short_task_coverage = overlap / min(len(left_tokens), len(right_tokens))
        return max(broad_overlap, short_task_coverage)

    @classmethod
    def _memory_candidate(
        cls,
        row: dict[str, Any],
        *,
        similarity: float,
        summary_limit: int,
        hint_limit: int,
    ) -> dict[str, Any]:
        payload = cls._payload_dict(row.get("payload"))
        success_count = int(row.get("success_count") or 0)
        reuse_accepted_count = cls._payload_int(payload, "reuseAcceptedCount")
        quality_score = cls._quality_score(
            success_count=success_count,
            accepted_reuse_count=reuse_accepted_count,
        )
        score = cls._rank_score(
            similarity=similarity,
            success_count=success_count,
            accepted_reuse_count=reuse_accepted_count,
            updated_at=row.get("updated_at"),
        )
        return {
            "memoryId": row.get("id"),
            "task": cls._clip(str(row.get("task_text") or ""), 240),
            "summary": cls._clip(str(row.get("memory_summary") or ""), summary_limit),
            "usageHint": cls._clip(str(row.get("usage_hint") or ""), hint_limit),
            "successCount": success_count,
            "reuseAcceptedCount": reuse_accepted_count,
            "similarity": round(similarity, 2),
            "qualityScore": round(quality_score, 2),
            "score": round(score, 2),
            "lastEventId": row.get("last_event_id"),
            "lastNodeId": row.get("last_node_id"),
        }

    @staticmethod
    def _payload_dict(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        if isinstance(value, str) and value.strip():
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError:
                return {}
            return parsed if isinstance(parsed, dict) else {}
        return {}

    @staticmethod
    def _payload_int(payload: dict[str, Any], key: str) -> int:
        value = payload.get(key)
        try:
            return max(int(value or 0), 0)
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _quality_score(*, success_count: int, accepted_reuse_count: int) -> float:
        return min(1.0, max(success_count + accepted_reuse_count, 0) / 4)

    @classmethod
    def _rank_score(
        cls,
        *,
        similarity: float,
        success_count: int,
        accepted_reuse_count: int,
        updated_at: Any,
    ) -> float:
        quality = cls._quality_score(
            success_count=success_count,
            accepted_reuse_count=accepted_reuse_count,
        )
        recency = cls._recency_score(updated_at)
        return min(1.0, similarity * 0.72 + quality * 0.18 + recency * 0.10)

    @staticmethod
    def _recency_score(updated_at: Any) -> float:
        if updated_at is None:
            return 0.0
        if isinstance(updated_at, str):
            try:
                updated_dt = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
            except ValueError:
                return 0.0
        elif isinstance(updated_at, datetime):
            updated_dt = updated_at
        else:
            return 0.0
        if updated_dt.tzinfo is None:
            updated_dt = updated_dt.replace(tzinfo=timezone.utc)
        age_days = max(
            (datetime.now(timezone.utc) - updated_dt.astimezone(timezone.utc)).days,
            0,
        )
        return 1 / (1 + age_days / 90)

    @classmethod
    def _token_set(cls, value: str) -> set[str]:
        normalized = cls._normalize_task(value)
        words = {word for word in normalized.split(" ") if len(word) >= 2}
        compact = normalized.replace(" ", "")
        if len(compact) >= 2:
            words.update(compact[index : index + 2] for index in range(len(compact) - 1))
        return words

    @staticmethod
    def _clip(value: str, limit: int) -> str:
        text_value = (value or "").strip()
        if len(text_value) <= limit:
            return text_value
        return f"{text_value[: limit - 1]}…"
