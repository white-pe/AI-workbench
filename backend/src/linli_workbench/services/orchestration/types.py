from __future__ import annotations
from typing import Any, TypedDict


class GraphState(TypedDict):
    event_id: str
    task_text: str
    outputs: dict[str, dict[str, Any]]
    current_node_id: str | None
