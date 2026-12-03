from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


AgentStreamEventType = Literal["text", "thought", "tool_call", "tool_result", "status", "error"]


class AgentStreamEvent(BaseModel):
    type: AgentStreamEventType
    delta: str | None = None
    snapshot: str | None = None
    title: str | None = None
    tool_name: str | None = None
    tool_input: Any | None = None
    tool_output: Any | None = None
    status: Literal["running", "done", "error"] | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

    @property
    def text(self) -> str:
        return self.snapshot or self.delta or ""

    @property
    def is_snapshot(self) -> bool:
        return self.snapshot is not None

