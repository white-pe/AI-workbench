"""Session storage keys and CoPaw session_id builders for converter pipeline."""

from __future__ import annotations

from linli_workbench.domain.workflow_spec import AgentSessionRecord
from linli_workbench.persistence.memory_store import now_datetime
from linli_workbench.persistence.records import EventRecord


def worker_session_key(agent_id: str) -> str:
    """Storage key for business Worker CoPaw session (per event + agentId)."""
    return agent_id


def converter_session_key(node_id: str) -> str:
    return f"{node_id}:converter"


def planning_session_key() -> str:
    return "manager:planning"


def build_worker_session_id(event_id: str, agent_id: str) -> str:
    return f"linli:{event_id}:{agent_id}"


def build_converter_session_id(event_id: str, node_id: str) -> str:
    return f"linli:{event_id}:{node_id}:manager:converter"


def build_planning_session_id(event_id: str) -> str:
    return f"linli:{event_id}:manager:planning"


def resolve_agent_session(
    record: EventRecord,
    storage_key: str,
    *,
    agent_id: str,
    session_id: str,
    user_id: str,
    channel: str,
) -> AgentSessionRecord:
    existing = record.agent_sessions.get(storage_key)
    now = now_datetime()
    if existing is not None:
        existing.updated_at = now
        existing.session_id = session_id
        existing.agent_id = agent_id
        return existing
    session = AgentSessionRecord(
        agent_id=agent_id,
        session_id=session_id,
        user_id=user_id,
        channel=channel,
        created_at=now,
        updated_at=now,
    )
    record.agent_sessions[storage_key] = session
    return session


def uses_converter_pipeline(run) -> bool:
    return bool(getattr(run, "converter_pipeline", False))
