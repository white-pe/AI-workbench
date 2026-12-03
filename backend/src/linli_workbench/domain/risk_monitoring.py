from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


RiskMonitorMode = Literal["off", "strict", "loose"]

LOOSE_RISK_STAGES = frozenset({"task_submission", "final_review"})

RiskCheckStage = Literal[
    "task_submission",
    "planning_review",
    "pre_node_execution",
    "post_node_execution",
    "execution_retry",
    "workflow_exception",
    "final_review",
]
RiskAssessmentLevel = Literal["none", "low", "medium", "high", "critical"]
RiskType = Literal[
    "prohibited_content",
    "information_fraud",
    "process_risk",
    "system_risk",
]


class RiskFinding(BaseModel):
    riskType: RiskType
    subType: str
    riskLevel: Literal["low", "medium", "high", "critical"]
    target: str = ""
    evidence: str = ""
    reason: str = ""
    recommendedAction: str = ""


class RiskRequiredHumanAction(BaseModel):
    actionType: Literal["review", "confirm", "approve", "remediate", "terminate"]
    description: str


class RiskAssessmentPayload(BaseModel):
    type: Literal["risk_assessment"] = "risk_assessment"
    monitorAgent: str = "risk_monitor"
    overallRiskLevel: RiskAssessmentLevel = "none"
    shouldBlock: bool = False
    summary: str
    findings: list[RiskFinding] = Field(default_factory=list)
    requiredHumanActions: list[RiskRequiredHumanAction] = Field(default_factory=list)
    checkedScopes: list[RiskType] = Field(default_factory=list)

    @model_validator(mode="after")
    def enforce_blocking_level(self) -> "RiskAssessmentPayload":
        self.shouldBlock = self.overallRiskLevel in ("high", "critical")
        return self


class RiskAssessmentRecord(RiskAssessmentPayload):
    id: str
    stage: RiskCheckStage
    target: dict[str, Any] = Field(default_factory=dict)
    monitorAgentId: str
    createdAt: str


def is_risk_stage_enabled(mode: RiskMonitorMode | str | None, stage: RiskCheckStage) -> bool:
    resolved = mode or "strict"
    if resolved == "off":
        return False
    if resolved == "loose":
        return stage in LOOSE_RISK_STAGES
    return True


FENCED_JSON_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.DOTALL)


def try_parse_risk_assessment(text: str) -> RiskAssessmentPayload | None:
    for raw in reversed(_json_candidates(text)):
        payload: dict[str, Any] | None = None
        if raw.get("type") == "risk_assessment" or "overallRiskLevel" in raw:
            payload = raw
        elif isinstance(raw.get("risk_assessment"), dict):
            payload = dict(raw["risk_assessment"])
        if payload is None:
            continue
        payload.setdefault("type", "risk_assessment")
        try:
            return RiskAssessmentPayload.model_validate(payload)
        except Exception:
            continue
    return None


def _json_candidates(text: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    chunks = [match.group(1) for match in FENCED_JSON_RE.finditer(text or "")]
    chunks.append((text or "").strip())
    for raw in chunks:
        if not raw:
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            candidates.append(item)
    return candidates
