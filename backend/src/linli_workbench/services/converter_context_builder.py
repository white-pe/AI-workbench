"""Build manager_converter context snapshot (converterContextVersion=2)."""

from __future__ import annotations

import json
from typing import Any

from linli_workbench.domain.workflow_routing import parse_routing_condition
from linli_workbench.domain.workflow_spec import AuditLogRecord, WorkflowNode, WorkflowRunRecord, WorkflowSpec
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.persistence.records import EventRecord
from linli_workbench.core.config import get_settings

CONVERTER_CONTEXT_VERSION = 2
WORKER_RAW_TEXT_MAX_LEN = 32768
USER_GUIDANCE_MAX = 3


def slim_prior_outputs(outputs: dict[str, Any]) -> dict[str, dict[str, Any]]:
    slim: dict[str, dict[str, Any]] = {}
    for node_id, output in outputs.items():
        if str(node_id).startswith("__") or not isinstance(output, dict):
            continue
        handoff = output.get("handoff") if isinstance(output.get("handoff"), dict) else {}
        entry: dict[str, Any] = {
            "status": output.get("status"),
            "summary": output.get("summary") or output.get("text") or "",
        }
        routing = handoff.get("routing") if isinstance(handoff, dict) else output.get("routing")
        if routing is not None:
            entry["routing"] = routing
        slim[str(node_id)] = entry
    return slim


def allowed_routing_for_node(spec: WorkflowSpec | None, node_id: str) -> list[str]:
    if spec is None:
        return []
    values: list[str] = []
    seen: set[str] = set()
    for edge in spec.edges:
        if edge.from_node != node_id or edge.kind != "condition" or not edge.condition:
            continue
        parsed = parse_routing_condition(edge.condition)
        if parsed and parsed not in seen:
            seen.add(parsed)
            values.append(parsed)
    return values


def _truncate_worker_raw_text(text: str) -> tuple[str, bool]:
    if len(text) <= WORKER_RAW_TEXT_MAX_LEN:
        return text, False
    return text[-WORKER_RAW_TEXT_MAX_LEN:], True


def _user_guidance_for_node(run: WorkflowRunRecord, node_id: str) -> list[dict[str, str]]:
    items = run.node_user_guidance.get(node_id, [])
    active = [g for g in items if g.consumed_at is None]
    recent = active[-USER_GUIDANCE_MAX:]
    return [{"text": (g.text or "")[:500]} for g in recent]


def _history_block(run: WorkflowRunRecord, node_id: str) -> dict[str, Any]:
    history: dict[str, Any] = {"userGuidance": _user_guidance_for_node(run, node_id)}
    items = run.node_user_guidance.get(node_id, [])
    active = [g for g in items if g.consumed_at is None]
    if not active:
        return history
    latest = active[-1]
    if latest.resolution_intent:
        history["userResolution"] = {
            "intent": latest.resolution_intent,
            "label": latest.selected_choice_label,
            "text": (latest.text or "")[:500],
        }
    if latest.answers:
        history["userAnswers"] = latest.answers
    return history


def _task_text_summary(record: EventRecord, task_text: str) -> str:
    from linli_workbench.domain.message_routing import collect_user_task_context

    latest, _ = collect_user_task_context(record)
    summary = record.summary
    fallback = getattr(summary, "description", None) or getattr(summary, "title", None) or ""
    base = (latest or task_text or fallback or "").strip()
    if len(base) <= 2000:
        return base
    return base[:2000] + "…"


def _compress_context(context: dict[str, Any], max_chars: int) -> dict[str, Any]:
    payload = json.dumps(context, ensure_ascii=False)
    if len(payload) <= max_chars:
        return context
    compressed = dict(context)
    history = compressed.get("history")
    if isinstance(history, dict) and history.get("userGuidance"):
        history = dict(history)
        history["userGuidance"] = []
        compressed["history"] = history
        payload = json.dumps(compressed, ensure_ascii=False)
    if len(payload) <= max_chars:
        return compressed
    workflow = compressed.get("workflow")
    if isinstance(workflow, dict) and workflow.get("priorOutputs"):
        workflow = dict(workflow)
        workflow["priorOutputs"] = {}
        compressed["workflow"] = workflow
        payload = json.dumps(compressed, ensure_ascii=False)
    if len(payload) <= max_chars:
        return compressed
    execution = compressed.get("execution")
    if isinstance(execution, dict):
        execution = dict(execution)
        raw = str(execution.get("workerRawText") or "")
        truncated, was_truncated = _truncate_worker_raw_text(raw[: max(0, max_chars // 4)])
        execution["workerRawText"] = truncated
        execution["workerRawTruncated"] = was_truncated or execution.get("workerRawTruncated", False)
        compressed["execution"] = execution
    return compressed


def build_converter_context(
    *,
    record: EventRecord,
    node: WorkflowNode,
    run: WorkflowRunRecord,
    state_outputs: dict[str, Any],
    worker_raw_text: str,
    task_text: str = "",
    worker_text_excluded: bool = False,
) -> tuple[dict[str, Any], list[AuditLogRecord]]:
    audits: list[AuditLogRecord] = []
    raw_text, truncated = _truncate_worker_raw_text(worker_raw_text or "")
    if truncated:
        audits.append(
            AuditLogRecord(
                action="workflow.converter_context_truncated",
                at=now_datetime(),
                payload={
                    "node_id": node.id,
                    "original_length": len(worker_raw_text or ""),
                    "kept_length": len(raw_text),
                    "strategy": "tail_only",
                },
            )
        )
    spec = record.workflow_spec
    routing = allowed_routing_for_node(spec, node.id)
    context: dict[str, Any] = {
        "converterContextVersion": CONVERTER_CONTEXT_VERSION,
        "event": {
            "eventId": record.summary.id,
            "taskTextSummary": _task_text_summary(record, task_text),
            "lifecycle": str(record.lifecycle),
        },
        "workflow": {
            "nodeId": node.id,
            "nodeTitle": node.title,
            "nodeDescription": node.description or "",
            "nodeRequiresHumanReview": node.requires_human_review,
            "priorOutputs": slim_prior_outputs(state_outputs),
        },
        "execution": {
            "workerRawText": raw_text,
            "workerRawTruncated": truncated,
        },
        "history": _history_block(run, node.id),
    }
    if routing:
        context["workflow"]["allowedRouting"] = routing
    if worker_text_excluded:
        context["execution"]["workerTextExcluded"] = True
    max_chars = get_settings().converter_context_max_chars
    context = _compress_context(context, max_chars)
    return context, audits
