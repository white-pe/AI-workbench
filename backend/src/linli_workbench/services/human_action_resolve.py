"""Validate and format human-action resolve payloads against pending questions."""

from __future__ import annotations

from typing import Any, Literal

from linli_workbench.core.exceptions import AppError
from linli_workbench.domain.agent_protocol import normalize_question_dict

ResolutionIntent = Literal["confirm", "supplement", "select", "answer_form"]
DETAIL_TEXT_MAX = 2000


def explicit_question_kind(question: dict[str, Any]) -> str | None:
    raw = question.get("questionKind") or question.get("question_kind")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def resolution_question_kind_for_confirm(
    action: dict[str, Any],
    *,
    question_index: int | None,
) -> str | None:
    source = str(action.get("source") or "")
    if source == "requires_human_review":
        return "flow_gate"
    if question_index is None:
        return None
    raw_questions = action.get("questions") or []
    if question_index < 0 or question_index >= len(raw_questions):
        return None
    question = raw_questions[question_index]
    if not isinstance(question, dict):
        return None
    return explicit_question_kind(question)


def normalize_pending_questions(action: dict[str, Any]) -> list[dict[str, Any]]:
    questions = action.get("questions") or []
    source = str(action.get("source") or "")
    fixed: list[dict[str, Any]] = []
    for item in questions:
        if not isinstance(item, dict):
            continue
        entry = normalize_question_dict(item, source=source)
        if entry:
            fixed.append(entry)
    return fixed


def _question_at(questions: list[dict[str, Any]], index: int) -> dict[str, Any]:
    if index < 0 or index >= len(questions):
        raise AppError("无效的问题序号", status_code=400)
    return questions[index]


def _choice_at(question: dict[str, Any], index: int) -> dict[str, Any]:
    choices = question.get("choices") or []
    if index < 0 or index >= len(choices):
        raise AppError("无效的选项序号", status_code=400)
    return choices[index]


def validate_resolve_payload(
    action: dict[str, Any],
    *,
    resolution_intent: ResolutionIntent,
    question_index: int | None,
    choice_index: int | None,
    label: str | None,
    detail_text: str | None,
    answers: list[dict[str, Any]] | None,
) -> tuple[str, ResolutionIntent, list[dict[str, Any]] | None]:
    """Return user-visible message text, canonical intent, optional structured answers."""
    questions = normalize_pending_questions(action)
    if not questions:
        raise AppError("待办缺少可回答的问题", status_code=400)

    if resolution_intent == "answer_form":
        if not answers:
            raise AppError("answer_form 需要 answers", status_code=400)
        lines: list[str] = []
        structured: list[dict[str, Any]] = []
        required_indexes = [i for i, q in enumerate(questions) if q.get("required", True)]
        answered_indexes: set[int] = set()
        for entry in answers:
            q_idx = int(entry.get("questionIndex", entry.get("question_index", -1)))
            answered_indexes.add(q_idx)
            question = _question_at(questions, q_idx)
            kind = question.get("questionKind", "business")
            if kind == "flow_gate":
                raise AppError("answer_form 不能包含 flow_gate 题", status_code=400)
            field = entry.get("field") or question.get("field")
            choice_idx = entry.get("choiceIndex", entry.get("choice_index"))
            choice_label = entry.get("label")
            text = (entry.get("text") or "").strip()
            if kind == "business":
                if choice_idx is None and not choice_label:
                    raise AppError(f"业务题 {field or q_idx} 需要选择选项", status_code=400)
                if choice_idx is not None:
                    choice = _choice_at(question, int(choice_idx))
                    choice_label = choice.get("label")
                if choice_label and _choice_requires_detail(choice_label) and not text:
                    raise AppError(f"选项「{choice_label}」需要补充说明", status_code=400)
                prefix = f"{field}：" if field else ""
                lines.append(f"{prefix}{choice_label or text}")
            else:
                if not text:
                    raise AppError(f"开放题 {field or q_idx} 需要填写说明", status_code=400)
                prefix = f"{field}：" if field else ""
                lines.append(f"{prefix}{text}")
            structured.append(
                {
                    "questionIndex": q_idx,
                    "field": field,
                    "choiceIndex": choice_idx,
                    "label": choice_label,
                    "text": text or None,
                }
            )
        missing = [i for i in required_indexes if i not in answered_indexes]
        if missing:
            raise AppError("请回答所有必填问题", status_code=400)
        return "\n".join(lines), "answer_form", structured

    if question_index is None:
        raise AppError("需要 questionIndex", status_code=400)
    question = _question_at(questions, question_index)
    raw_questions = action.get("questions") or []
    raw_question = (
        raw_questions[question_index]
        if isinstance(raw_questions, list)
        and 0 <= question_index < len(raw_questions)
        and isinstance(raw_questions[question_index], dict)
        else question
    )
    kind = question.get("questionKind", "business")

    if resolution_intent == "confirm":
        source = str(action.get("source") or "")
        explicit_kind = explicit_question_kind(raw_question)
        if source != "requires_human_review":
            if explicit_kind not in (None, "flow_gate"):
                raise AppError(
                    "confirm 仅用于 flow_gate；业务确认请通过选项提交（select）",
                    status_code=400,
                )
            if explicit_kind is None:
                raise AppError(
                    "缺少 questionKind=flow_gate，业务决策请通过选项提交（select）",
                    status_code=400,
                )
        if kind != "flow_gate":
            raise AppError("confirm 仅用于 flow_gate", status_code=400)
        if choice_index is None:
            raise AppError("confirm 需要 choiceIndex", status_code=400)
        choice = _choice_at(question, choice_index)
        if choice.get("resolutionIntent") != "confirm":
            raise AppError("选项与 resolutionIntent 不一致", status_code=400)
        confirm_label = (label or choice.get("label") or "").strip()
        if label and choice.get("label") and label.strip() != choice.get("label"):
            raise AppError("label 与选项不匹配", status_code=400)
        return f"已确认：{confirm_label}", "confirm", None

    detail = (detail_text or "").strip()
    if resolution_intent == "supplement":
        if kind != "flow_gate":
            raise AppError("supplement 用于 flow_gate 补充说明", status_code=400)
        if not detail:
            raise AppError("请填写补充说明", status_code=400)
        if len(detail) > DETAIL_TEXT_MAX:
            raise AppError("补充说明过长", status_code=400)
        prefix = f"【{label}】" if label else ""
        return f"需要修改：{prefix}{detail}".strip(), "supplement", None

    if resolution_intent == "select":
        if kind not in ("business", "open"):
            raise AppError("select 用于 business/open", status_code=400)
        if kind == "open":
            if not detail:
                raise AppError("请填写说明", status_code=400)
            field = question.get("field")
            prefix = f"{field}：" if field else ""
            return f"{prefix}{detail}", "select", None
        if choice_index is None:
            raise AppError("业务题需要 choiceIndex", status_code=400)
        choice = _choice_at(question, choice_index)
        if choice.get("resolutionIntent") != "select":
            raise AppError("选项与 resolutionIntent 不一致", status_code=400)
        choice_label = (label or choice.get("label") or "").strip()
        if label and choice.get("label") and label.strip() != choice.get("label"):
            raise AppError("label 与选项不匹配", status_code=400)
        if _choice_requires_detail(choice_label) and not detail:
            raise AppError(f"选项「{choice_label}」需要补充说明", status_code=400)
        field = question.get("field")
        prefix = f"已选择 {field}：" if field else "已选择："
        body = choice_label if choice_label else detail
        if detail and choice_label:
            body = f"{choice_label}（{detail}）"
        return f"{prefix}{body}", "select", None

    raise AppError("不支持的 resolutionIntent", status_code=400)


def _choice_requires_detail(label: str) -> bool:
    text = (label or "").strip()
    return bool(text and ("其他" in text or "手动" in text))
