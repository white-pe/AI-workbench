"""Workflow branch routing: condition DSL and output routing extraction."""

from __future__ import annotations

import re
from typing import Any, Literal

RoutingValue = Literal["pass", "revise", "escalate"]

ROUTING_VALUES: frozenset[str] = frozenset({"pass", "revise", "escalate"})

_ROUTING_CONDITION_RE = re.compile(
    r"^\s*(?:(?:output\.|structuredData\.)?routing|handoff\.routing)\s*==\s*['\"](?P<value>pass|revise|escalate)['\"]\s*$",
    re.IGNORECASE,
)


def normalize_routing_value(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip().lower()
    if normalized in ROUTING_VALUES:
        return normalized
    return None


def extract_routing_from_output(output: dict[str, Any]) -> str | None:
    """Read routing from graph node output (promoted by orchestration)."""
    direct = normalize_routing_value(output.get("routing"))
    if direct is not None:
        return direct
    structured = output.get("structuredData")
    if isinstance(structured, dict):
        return normalize_routing_value(structured.get("routing"))
    handoff = output.get("handoff")
    if isinstance(handoff, dict):
        return normalize_routing_value(handoff.get("routing"))
    return None


def extract_routing_from_agent_result(
    *,
    handoff: dict[str, Any] | None,
    structured_data: dict[str, Any] | None,
) -> tuple[str | None, bool]:
    """Return (routing, used_structured_fallback)."""
    if isinstance(handoff, dict):
        value = normalize_routing_value(handoff.get("routing"))
        if value is not None:
            return value, False
    if isinstance(structured_data, dict):
        value = normalize_routing_value(structured_data.get("routing"))
        if value is not None:
            return value, True
    return None, False


def parse_routing_condition(condition: str) -> str | None:
    """Parse `routing == 'pass'` style conditions; return routing value or None."""
    if not condition or not condition.strip():
        return None
    match = _ROUTING_CONDITION_RE.match(condition.strip())
    if not match:
        return None
    return normalize_routing_value(match.group("value"))


def evaluate(condition: str, output: dict[str, Any]) -> bool:
    expected = parse_routing_condition(condition)
    if expected is None:
        return False
    actual = extract_routing_from_output(output)
    return actual == expected


def condition_label(condition: str) -> str:
    value = parse_routing_condition(condition)
    if value == "pass":
        return "通过"
    if value == "revise":
        return "补充澄清"
    if value == "escalate":
        return "升级"
    return condition
