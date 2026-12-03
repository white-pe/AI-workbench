from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from linli_workbench.domain.agent_protocol import (
    ManagerClarification,
    ManagerPlan,
    ProtocolParseError,
    parse_manager_plan,
    try_parse_agent_result,
    try_parse_manager_clarification,
)
from linli_workbench.domain.risk_monitoring import RiskAssessmentPayload, try_parse_risk_assessment
from linli_workbench.core.config import get_settings
from linli_workbench.services.protocol_prompt import (
    MANAGER_CONVERTER_SKILL_NAME,
    MANAGER_SKILL_NAME,
)

MAX_PROTOCOL_RETRIES = 1


class ProtocolKind(str, Enum):
    MANAGER = "manager"
    MANAGER_CONVERTER = "manager_converter"
    RISK_ASSESSMENT = "risk_assessment"


def max_converter_retries() -> int:
    return max(0, get_settings().manager_converter_max_retries)


def build_retry_suffix(
    kind: ProtocolKind,
    *,
    parse_error: str | None = None,
) -> str:
    err_hint = f" 解析错误：{parse_error[:200]}" if parse_error else ""
    if kind == ProtocolKind.MANAGER:
        body = (
            "【系统】上一轮协议 JSON 无法解析。"
            f"请先阅读并遵守技能 {MANAGER_SKILL_NAME} 中的输出格式规定，再重试："
            "最终回复仅输出一个 fenced json 代码块（格式见该技能）。"
        )
    elif kind == ProtocolKind.MANAGER_CONVERTER:
        body = (
            "【系统】上一轮 agent_result JSON 无法解析。"
            f"请先阅读并遵守技能 {MANAGER_CONVERTER_SKILL_NAME} 中的输出格式规定，再重试："
            "最终回复仅输出一个 fenced json 代码块（type=agent_result，v2 字段）。"
        )
    elif kind == ProtocolKind.RISK_ASSESSMENT:
        body = (
            "【系统】上一轮 risk_assessment JSON 无法解析。"
            "请仅输出一个 ```json 代码块，type=risk_assessment（含 overallRiskLevel、summary、findings）。"
        )
    else:
        body = "【系统】上一轮 JSON 无法解析，请按技能规定的 fenced json 格式重试。"
    return f"\n\n{body}{err_hint}"


def parse_for_kind(kind: ProtocolKind, text: str) -> BaseModel | None:
    if kind == ProtocolKind.MANAGER_CONVERTER:
        return try_parse_agent_result(text)
    if kind == ProtocolKind.RISK_ASSESSMENT:
        return try_parse_risk_assessment(text)
    if kind == ProtocolKind.MANAGER:
        clarification = try_parse_manager_clarification(text)
        if clarification is not None:
            return clarification
        try:
            return parse_manager_plan(text)
        except ProtocolParseError:
            return None
    return None


def protocol_parse_error_for_kind(kind: ProtocolKind, text: str) -> str | None:
    """Return a short error detail when parse_for_kind fails."""
    parsed = parse_for_kind(kind, text)
    if parsed is not None:
        return None
    if kind == ProtocolKind.MANAGER_CONVERTER:
        from linli_workbench.domain.agent_protocol import parse_agent_result

        try:
            parse_agent_result(text)
        except ProtocolParseError as exc:
            return str(exc)
    elif kind == ProtocolKind.MANAGER:
        try:
            parse_manager_plan(text)
        except ProtocolParseError as exc:
            return str(exc)
    return "未找到合法协议 JSON"


def manager_parse_outcome(text: str) -> tuple[ManagerPlan | ManagerClarification | None, str | None]:
    """Parse manager output; returns (model, error_detail)."""
    clarification = try_parse_manager_clarification(text)
    if clarification is not None:
        return clarification, None
    try:
        return parse_manager_plan(text), None
    except ProtocolParseError as exc:
        return None, str(exc)


def risk_parse_outcome(text: str) -> tuple[RiskAssessmentPayload | None, str | None]:
    payload = try_parse_risk_assessment(text)
    if payload is not None:
        return payload, None
    return None, "未找到合法 risk_assessment JSON"
