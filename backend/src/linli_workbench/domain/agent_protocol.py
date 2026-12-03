from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from linli_workbench.domain.business_write import BusinessWrite
from linli_workbench.domain.workflow_spec import ProtocolUserMention, WorkflowSpec


AgentResultStatus = Literal["OK", "NEED_HUMAN", "BLOCKED", "FAILED"]
QuestionKind = Literal["flow_gate", "business", "open"]
ResolutionIntent = Literal["confirm", "supplement", "select"]

_CONFIRM_LABEL_RE = re.compile(r"确认|继续|无误|^OK$", re.IGNORECASE)
_SUPPLEMENT_LABEL_RE = re.compile(r"修改|补充|重试", re.IGNORECASE)


class AgentQuestionChoice(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    label: str
    resolution_intent: ResolutionIntent = Field(default="select", alias="resolutionIntent")


class AgentQuestion(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    field: str | None = None
    reason: str
    question_kind: QuestionKind = Field(default="business", alias="questionKind")
    options: list[str] = Field(default_factory=list)
    choices: list[AgentQuestionChoice] = Field(default_factory=list)
    required: bool = True


class AgentArtifact(BaseModel):
    name: str
    type: str = "text"
    description: str | None = None
    url: str | None = None
    objectKey: str | None = None
    localPath: str | None = None


class AgentHandoff(BaseModel):
    nextSuggestedNode: str | None = None
    requestedStateAction: str | None = None
    routing: Literal["pass", "revise", "escalate"] | None = None
    notes: str = ""


class AgentResult(BaseModel):
    type: Literal["agent_result"] = "agent_result"
    status: AgentResultStatus = "OK"
    summary: str
    needHumanReview: bool = False
    questions: list[AgentQuestion] = Field(default_factory=list)
    structuredData: dict[str, Any] = Field(default_factory=dict)
    business_writes: list[BusinessWrite] = Field(default_factory=list, alias="businessWrites")
    artifacts: list[AgentArtifact] = Field(default_factory=list)
    handoff: AgentHandoff = Field(default_factory=AgentHandoff)
    errors: list[str] = Field(default_factory=list)
    mentions: list[ProtocolUserMention] = Field(default_factory=list)


class ManagerPlan(BaseModel):
    type: Literal["manager_plan"] = "manager_plan"
    planningText: str
    riskReview: str = ""
    workflowSpec: WorkflowSpec
    assumptions: list[str] = Field(default_factory=list)


class ManagerClarification(BaseModel):
    type: Literal["manager_clarification"] = "manager_clarification"
    clarificationText: str
    questions: list[AgentQuestion] = Field(default_factory=list)
    missingInfo: list[str] = Field(default_factory=list)


class ProtocolParseError(ValueError):
    pass


# Node output keys agents often place at agent_result top level (outside structuredData).
_AGENT_STRUCTURED_OUTPUT_KEYS = (
    "material_intake_report",
    "structured_draft",
    "confirmed_draft",
    "final_draft_preview",
    "internal_review_report",
    "query_candidates",
    "comparisonStatus",
)

FENCED_JSON_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.DOTALL)
INCOMPLETE_FENCE_TAIL_RE = re.compile(r"```(?:json)?\s*[\s\S]*$", re.DOTALL | re.IGNORECASE)
# Streaming chunks may split ``` and json across deltas (e.g. prose ending with 「。json」).
_INCOMPLETE_FENCE_TAIL_PATTERNS: tuple[re.Pattern[str], ...] = (
    INCOMPLETE_FENCE_TAIL_RE,
    re.compile(r"```\s*$", re.IGNORECASE),
    re.compile(r"```j(?:s(?:o(?:n)?)?)?\s*$", re.IGNORECASE),
    re.compile(r"\n{2,}\s*json\s*$", re.IGNORECASE),
    re.compile(r"(?<=[。．.!?])\s*json\s*$", re.IGNORECASE),
)

DISPLAY_PREVIEW_MAX_LEN = 500


def extract_prose_before_protocol(text: str) -> str:
    """Return human-readable text before the first protocol JSON block."""
    if not text or not text.strip():
        return ""

    fence_match = FENCED_JSON_RE.search(text)
    if fence_match is not None:
        return text[: fence_match.start()].strip()

    for raw in _extract_json_objects(text):
        idx = text.find(raw)
        if idx >= 0:
            candidate = text[:idx].strip()
            if candidate:
                return candidate

    stripped = text.strip()
    if stripped.startswith("{") and _looks_like_protocol_json(stripped):
        return ""
    return stripped


def strip_incomplete_protocol_tail(text: str) -> str:
    """Remove trailing incomplete fenced JSON while streaming."""
    if not text:
        return ""
    cleaned = text
    for pattern in _INCOMPLETE_FENCE_TAIL_PATTERNS:
        cleaned = pattern.sub("", cleaned).rstrip()
    return cleaned


def _protocol_body_summary_fallback(parsed: Any) -> str:
    """Card-body fallback when CoPaw message prose is empty (protocol-only output)."""
    if parsed is None:
        return ""
    if isinstance(parsed, AgentResult):
        summary = (parsed.summary or "").strip()
        if summary:
            return summary
        inferred = _infer_agent_summary(parsed.model_dump())
        return inferred or "节点执行完成。"
    if isinstance(parsed, ManagerClarification):
        return (parsed.clarificationText or "").strip()
    if isinstance(parsed, ManagerPlan):
        return (parsed.planningText or "").strip() or "已完成任务理解与意图链编排。"
    return ""


def message_body_for_card_display(
    text: str,
    parsed_result: Any = None,
    *,
    allow_summary_fallback: bool = False,
) -> str:
    """Human-visible card body from CoPaw message stream (hides protocol JSON).

    When allow_summary_fallback is True and prose is empty, uses protocol fields
    (e.g. agent_result.summary) only as a last resort.
    """
    prose = extract_prose_before_protocol(strip_incomplete_protocol_tail(text or ""))
    if prose:
        return prose
    if allow_summary_fallback:
        return _protocol_body_summary_fallback(parsed_result)
    return ""


def sanitize_stream_text_for_display(text: str, parsed_result: AgentResult | None) -> str:
    """Pick card-visible body text; never surface raw agent_result JSON when avoidable."""
    if parsed_result is not None:
        summary = (parsed_result.summary or "").strip()
        if summary:
            return summary
        inferred = _infer_agent_summary(parsed_result.model_dump())
        if inferred:
            return inferred
        return "节点执行完成。"

    prose = extract_prose_before_protocol(text)
    if prose:
        return prose

    stripped = (text or "").strip()
    if not stripped:
        return "（无文本输出）"
    if _looks_like_protocol_json(stripped):
        if len(stripped) <= DISPLAY_PREVIEW_MAX_LEN:
            return "（结构化结果见下方详情）"
        return "（结构化结果见下方详情）"
    if len(stripped) <= DISPLAY_PREVIEW_MAX_LEN:
        return stripped
    return stripped[:DISPLAY_PREVIEW_MAX_LEN] + "…"


def _looks_like_protocol_json(text: str) -> bool:
    lowered = text.lower()
    return (
        '"agent_result"' in lowered
        or '"type"' in lowered
        and "agent_result" in lowered
        or text.strip().startswith("{")
        and ('"status"' in lowered or '"summary"' in lowered or '"structureddata"' in lowered)
    )


def parse_manager_plan(text: str) -> ManagerPlan:
    return _parse_protocol_payload(_strip_stream_display_artifacts(text), "manager_plan", ManagerPlan)


def parse_manager_clarification(text: str) -> ManagerClarification:
    return _parse_protocol_payload(
        _strip_stream_display_artifacts(text),
        "manager_clarification",
        ManagerClarification,
    )


def _normalize_manager_clarification_payload(normalized: dict[str, Any]) -> dict[str, Any]:
    _normalize_agent_questions(normalized)
    if "clarificationText" not in normalized and "message" in normalized:
        normalized["clarificationText"] = normalized["message"]
    normalized.pop("workflowSpec", None)
    normalized.pop("workflow", None)
    missing = normalized.get("missingInfo")
    if not isinstance(missing, list):
        normalized["missingInfo"] = []
    return normalized


def try_parse_manager_clarification(text: str) -> ManagerClarification | None:
    try:
        return parse_manager_clarification(text)
    except ProtocolParseError:
        cleaned = _strip_stream_display_artifacts(text)
        for obj in reversed(_candidate_json_objects(cleaned)):
            if obj.get("type") != "manager_clarification":
                continue
            clarification_text = obj.get("clarificationText")
            if not isinstance(clarification_text, str) or not clarification_text.strip():
                continue
            payload = _normalize_manager_clarification_payload(dict(obj))
            try:
                return ManagerClarification.model_validate(payload)
            except ValidationError:
                return ManagerClarification(
                    clarificationText=clarification_text.strip(),
                    missingInfo=[
                        str(item).strip()
                        for item in (payload.get("missingInfo") or [])
                        if str(item).strip()
                    ],
                    questions=[],
                )
        return None


def _strip_stream_display_artifacts(text: str) -> str:
    cleaned = (text or "").strip()
    for junk in ("（无文本输出）json", "（无文本输出）"):
        while cleaned.startswith(junk):
            cleaned = cleaned[len(junk) :].lstrip()
    return cleaned


def parse_agent_result(text: str) -> AgentResult:
    return _parse_protocol_payload(text, "agent_result", AgentResult)


def apply_agent_result_v2_consumer_view(result: AgentResult) -> AgentResult:
    """Strip deprecated v2 fields after parse; orchestration must not consume them."""
    result.structuredData = {}
    result.business_writes = []
    result.artifacts = []
    return result


def try_parse_agent_result(text: str) -> AgentResult | None:
    try:
        return apply_agent_result_v2_consumer_view(parse_agent_result(text))
    except ProtocolParseError:
        return None


def validate_agent_result_v2_semantics(result: AgentResult) -> list[str]:
    """Skill-level checks beyond Pydantic (manager_converter path)."""
    violations: list[str] = []
    status = result.status

    if status == "NEED_HUMAN":
        if not result.questions:
            violations.append("NEED_HUMAN 状态必须包含非空 questions")
        for idx, question in enumerate(result.questions):
            if not (question.reason or "").strip():
                violations.append(f"questions[{idx}] 缺少 reason")

    if status in ("BLOCKED", "FAILED"):
        if not any(str(item).strip() for item in result.errors):
            violations.append(f"{status} 状态必须包含非空 errors")

    if status != "OK" and result.handoff.routing is not None:
        violations.append(f"{status} 状态时 handoff.routing 必须为 null")

    if status == "OK":
        summary = (result.summary or "").strip()
        if len(summary) < 24:
            violations.append(
                "status=OK 时 summary 过短，须写回看式交接摘要"
                "（本节点完成项、关键事实；勿写下游节点任务或「勿重做」清单）"
            )

    return violations


def _parse_protocol_payload(text: str, expected_type: str, model: type[BaseModel]):
    errors: list[str] = []
    candidates = _candidate_json_objects(text)
    for obj in reversed(candidates):
        payload = _unwrap_payload(obj, expected_type)
        if payload is None:
            continue
        payload = _normalize_payload(payload, expected_type)
        try:
            return model.model_validate(payload)
        except ValidationError as exc:
            errors.append(str(exc))
    detail = f"未找到合法的 {expected_type} JSON"
    if errors:
        detail += "；" + "；".join(errors[:2])
    raise ProtocolParseError(detail)


def _unwrap_payload(obj: dict[str, Any], expected_type: str) -> dict[str, Any] | None:
    if obj.get("type") == expected_type:
        return obj
    nested = obj.get(expected_type)
    if isinstance(nested, dict):
        nested.setdefault("type", expected_type)
        return nested
    if expected_type == "agent_result" and ("status" in obj or "message" in obj):
        obj.setdefault("type", expected_type)
        return obj
    return None


def _normalize_payload(payload: dict[str, Any], expected_type: str) -> dict[str, Any]:
    normalized = dict(payload)
    if expected_type == "manager_plan" and "workflowSpec" not in normalized and "workflow" in normalized:
        normalized["workflowSpec"] = normalized["workflow"]
    if expected_type == "manager_plan":
        workflow = normalized.get("workflowSpec")
        if isinstance(workflow, dict):
            nodes = workflow.get("nodes")
            node_ids = {
                node.get("id")
                for node in nodes
                if isinstance(node, dict) and isinstance(node.get("id"), str)
            }
            edges = workflow.get("edges")
            if isinstance(edges, list):
                cleaned: list[dict[str, Any]] = []
                for edge in edges:
                    if not isinstance(edge, dict):
                        continue
                    to_node = edge.get("to")
                    from_node = edge.get("from") or edge.get("from_node")
                    if to_node in ("__end__", "END", "__END__"):
                        continue
                    if from_node not in node_ids or to_node not in node_ids:
                        continue
                    cleaned.append(edge)
                workflow["edges"] = cleaned
    if expected_type == "agent_result":
        if "summary" not in normalized and "message" in normalized:
            normalized["summary"] = normalized["message"]
        if "structuredData" not in normalized and "data" in normalized:
            normalized["structuredData"] = normalized["data"]
        _hoist_agent_structured_data(normalized)
        _normalize_agent_questions(normalized)
        inferred_summary = _infer_agent_summary(normalized)
        if inferred_summary and not normalized.get("summary"):
            normalized["summary"] = inferred_summary
        if normalized.get("status") == "NEED_HUMAN":
            normalized.setdefault("needHumanReview", True)
            normalized.setdefault("summary", "需要您确认或补充信息后继续。")
        elif not normalized.get("summary"):
            normalized.setdefault("summary", _infer_agent_summary(normalized) or "节点执行完成。")
    if expected_type == "manager_clarification":
        return _normalize_manager_clarification_payload(normalized)
    return normalized


def _hoist_agent_structured_data(normalized: dict[str, Any]) -> None:
    """Move legacy top-level node outputs into structuredData before model validation."""
    structured = normalized.get("structuredData")
    if not isinstance(structured, dict):
        structured = {} if structured is None else dict(structured)
    else:
        structured = dict(structured)

    for key in _AGENT_STRUCTURED_OUTPUT_KEYS:
        if key not in normalized or key in structured:
            continue
        value = normalized.pop(key)
        if value is not None:
            structured[key] = value

    if structured:
        normalized["structuredData"] = structured


def try_extract_unvalidated_agent_payload(text: str) -> dict[str, Any] | None:
    """Best-effort agent_result dict for display when strict validation fails."""
    for obj in reversed(_candidate_json_objects(text)):
        payload = _unwrap_payload(obj, "agent_result")
        if payload is None:
            continue
        return _normalize_payload(payload, "agent_result")
    return None


def _infer_choice_intent(label: str, question_kind: QuestionKind) -> ResolutionIntent:
    text = (label or "").strip()
    if question_kind == "flow_gate":
        if _CONFIRM_LABEL_RE.search(text):
            return "confirm"
        if _SUPPLEMENT_LABEL_RE.search(text):
            return "supplement"
    return "select"


def normalize_question_dict(
    item: dict[str, Any],
    *,
    source: str | None = None,
) -> dict[str, Any] | None:
    reason = item.get("reason") or item.get("message") or item.get("description")
    if not reason:
        return None
    raw_kind = item.get("questionKind") or item.get("question_kind")
    question_kind: QuestionKind
    if raw_kind in ("flow_gate", "business", "open"):
        question_kind = raw_kind
    elif source == "requires_human_review":
        question_kind = "flow_gate"
    else:
        question_kind = "business"

    choices_raw = item.get("choices")
    choices: list[dict[str, Any]] = []
    if isinstance(choices_raw, list) and choices_raw:
        for choice in choices_raw:
            if not isinstance(choice, dict):
                continue
            label = str(choice.get("label") or "").strip()
            if not label:
                continue
            intent = choice.get("resolutionIntent") or choice.get("resolution_intent")
            if intent not in ("confirm", "supplement", "select"):
                intent = _infer_choice_intent(label, question_kind)
            choices.append({"label": label, "resolutionIntent": intent})
    options = item.get("options") or []
    if isinstance(options, list) and options and not choices:
        for opt in options:
            label = str(opt).strip()
            if not label:
                continue
            choices.append(
                {
                    "label": label,
                    "resolutionIntent": _infer_choice_intent(label, question_kind),
                }
            )

    if not choices and question_kind != "open":
        if options:
            question_kind = "business"
        elif source == "requires_human_review":
            question_kind = "flow_gate"
        else:
            question_kind = "open"
    if not choices and question_kind == "business":
        question_kind = "open"

    intents = {c["resolutionIntent"] for c in choices}
    if "confirm" in intents or "supplement" in intents:
        if "select" in intents:
            question_kind = "business"
            for choice in choices:
                if choice["resolutionIntent"] in ("confirm", "supplement"):
                    choice["resolutionIntent"] = "select"
        else:
            question_kind = "flow_gate"

    return {
        "field": item.get("field"),
        "reason": str(reason),
        "questionKind": question_kind,
        "options": list(options) if isinstance(options, list) else [],
        "choices": choices,
        "required": item.get("required", True),
    }


def _normalize_agent_questions(normalized: dict[str, Any]) -> None:
    questions = normalized.get("questions")
    if isinstance(questions, list) and questions:
        fixed: list[dict[str, Any]] = []
        for item in questions:
            if not isinstance(item, dict):
                continue
            entry = normalize_question_dict(item)
            if entry:
                fixed.append(entry)
        if fixed:
            normalized["questions"] = fixed
        return

    pending = normalized.get("pending_human_action")
    if isinstance(pending, dict):
        reason = pending.get("description") or pending.get("reason") or pending.get("summary")
        if reason:
            entry = normalize_question_dict(
                {"reason": str(reason), "required": True},
            )
            if entry:
                normalized.setdefault("questions", [entry])


def _infer_agent_summary(normalized: dict[str, Any]) -> str | None:
    for key in ("summary", "message"):
        value = normalized.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    pending = normalized.get("pending_human_action")
    if isinstance(pending, dict):
        for key in ("description", "summary", "reason", "message"):
            value = pending.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

    questions = normalized.get("questions")
    if isinstance(questions, list) and questions:
        first = questions[0]
        if isinstance(first, dict):
            field = first.get("field")
            reason = first.get("reason") or first.get("message") or first.get("description")
            if isinstance(reason, str) and reason.strip():
                return f"{field}：{reason.strip()}" if field else reason.strip()

    handoff = normalized.get("handoff")
    if isinstance(handoff, dict):
        notes = handoff.get("notes")
        if isinstance(notes, str) and notes.strip():
            return notes.strip()

    errors = normalized.get("errors")
    if isinstance(errors, list):
        parts = [str(item).strip() for item in errors if str(item).strip()]
        if parts:
            return "；".join(parts)

    for report_key in (
        "material_intake_report",
        "structured_draft",
        "confirmed_draft",
        "final_draft_preview",
    ):
        report = normalized.get(report_key)
        if not isinstance(report, dict):
            continue
        missing = report.get("缺失材料") or report.get("missing_materials")
        if isinstance(missing, list):
            items = [str(item).strip() for item in missing if str(item).strip()]
            if items:
                return f"请补充：{'、'.join(items)}"
        check_result = report.get("check_result") or report.get("检查结果")
        if isinstance(check_result, str) and check_result.strip():
            return check_result.strip()

    return None


def _candidate_json_objects(text: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    stripped = text.strip()
    for raw in [match.group(1) for match in FENCED_JSON_RE.finditer(text)]:
        parsed = _loads_object(raw)
        if parsed is None:
            parsed = _loads_object(_repair_json(raw))
        if parsed is not None:
            candidates.append(parsed)
    parsed = _loads_object(stripped)
    if parsed is None:
        parsed = _loads_object(_repair_json(stripped))
    if parsed is not None:
        candidates.append(parsed)
    for raw in _extract_json_objects(text):
        parsed = _loads_object(raw)
        if parsed is None:
            parsed = _loads_object(_repair_json(raw))
        if parsed is not None:
            candidates.append(parsed)
    return candidates


def _extract_json_objects(text: str) -> list[str]:
    objects: list[str] = []
    depth = 0
    start: int | None = None
    in_string = False
    escaped = False

    for idx, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
            continue
        if char == "{":
            if depth == 0:
                start = idx
            depth += 1
        elif char == "}" and depth:
            depth -= 1
            if depth == 0 and start is not None:
                objects.append(text[start : idx + 1])
                start = None
    return objects


def _repair_json(raw: str) -> str:
    repaired = raw.strip()
    # LLM 常在中文叙述里嵌入未转义的 ASCII 引号（如："你是谁？"），会破坏 JSON。
    repaired = re.sub(
        r'(?<=[\u4e00-\u9fff：，。；!?])"([^"\n]{1,120})"(?=[\u4e00-\u9fff，。；.!?,"\s,\]}])',
        r"'\1'",
        repaired,
    )
    repaired = re.sub(r",(\s*[}\]])", r"\1", repaired)
    open_braces = repaired.count("{")
    close_braces = repaired.count("}")
    if open_braces > close_braces:
        repaired += "}" * (open_braces - close_braces)
    for key in ("inputs", "outputs"):
        repaired = re.sub(
            rf'("{key}"\s*:\s*)[A-Za-z0-9_\-]+"?\s*,\s*("[^"]+"(?:\s*,\s*"[^"]+")*\s*\])',
            r"\1[\2",
            repaired,
        )
    return repaired


def _loads_object(raw: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def build_converter_display_text(parsed: AgentResult | None) -> str:
    """Markdown body for converter card: summary + handoff notes + errors (not questions)."""
    if parsed is None:
        return ""
    parts: list[str] = []
    summary = (parsed.summary or "").strip()
    if summary:
        parts.append(summary)
    notes = (parsed.handoff.notes or "").strip()
    if notes:
        parts.append(f"交接说明：{notes}")
    if parsed.errors:
        err_lines = "\n".join(f"- {e}" for e in parsed.errors)
        parts.append(f"问题：\n{err_lines}")
    return "\n\n".join(parts)
