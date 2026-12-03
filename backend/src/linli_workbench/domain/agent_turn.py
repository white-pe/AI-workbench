from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal


def new_agent_turn_message_id(event_id: str) -> str:
    """One workbench MessageAgent per agent turn (planning, worker node, etc.)."""
    turn_ts = int(time.time() * 1000)
    return f"msg-agent-{event_id}-{turn_ts}"


@dataclass(frozen=True)
class AgentTurnContext:
    message_id: str
    actor_name: str
    actor_role: str
    actor_type: Literal["manager", "agent"]
    agent_id: str | None
    node_id: str | None
    workflow_node_id: str | None
    initial_summary: str
    execution_phase: Literal["worker", "converter"] | None = None
    linked_message_id: str | None = None
