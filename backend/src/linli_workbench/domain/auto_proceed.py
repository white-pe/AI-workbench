"""Detect human gates that can be auto-confirmed when autoProceedEnabled is on."""

from __future__ import annotations

from typing import Any

from linli_workbench.domain.agent_protocol import normalize_question_dict


def normalize_pending_questions(
    questions: list[dict[str, Any]] | None,
    *,
    source: str | None = None,
) -> list[dict[str, Any]]:
    fixed: list[dict[str, Any]] = []
    for item in questions or []:
        if not isinstance(item, dict):
            continue
        entry = normalize_question_dict(item, source=source)
        if entry:
            fixed.append(entry)
    return fixed


def find_confirm_choice(
    questions: list[dict[str, Any]] | None,
    *,
    source: str | None = None,
) -> tuple[int, int, str] | None:
    normalized = normalize_pending_questions(questions, source=source)
    for question_index, question in enumerate(normalized):
        for choice_index, choice in enumerate(question.get("choices") or []):
            if choice.get("resolutionIntent") == "confirm":
                label = str(choice.get("label") or "").strip()
                if label:
                    return question_index, choice_index, label
    return None


def is_auto_proceed_eligible(
    *,
    source: str | None,
    status: str | None,
    questions: list[dict[str, Any]] | None,
) -> bool:
    if source == "requires_human_review":
        return True
    if source != "agent_result":
        return False
    if (status or "").upper() != "NEED_HUMAN":
        return False
    normalized = normalize_pending_questions(questions, source=source)
    if not normalized:
        return False
    if not all(q.get("questionKind") == "flow_gate" for q in normalized):
        return False
    return find_confirm_choice(normalized, source=source) is not None
