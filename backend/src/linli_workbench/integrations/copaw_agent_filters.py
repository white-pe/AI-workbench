from __future__ import annotations

from pathlib import Path

from linli_workbench.integrations.qwenpaw import CopawAgentListItem
from linli_workbench.persistence.manager_repository import JsonFileManagerRepository
from linli_workbench.schemas.agent import ManagerCatalogItem

BUILTIN_AGENT_IDS = frozenset(
    {
        "CoPaw_QA_Agent_0.1beta1",
        "QwenPaw_QA_Agent_0.2",
    }
)


def is_builtin_agent(agent_id: str) -> bool:
    if agent_id in BUILTIN_AGENT_IDS:
        return True
    return agent_id.startswith("CoPaw_QA_Agent_") or agent_id.startswith("QwenPaw_QA_Agent_")


def manager_qwenpaw_ids(
    managers: list[ManagerCatalogItem] | None = None,
    *,
    manager_repository: JsonFileManagerRepository | None = None,
) -> set[str]:
    if managers is None:
        repo = manager_repository or JsonFileManagerRepository()
        managers = repo.load_all()
    ids: set[str] = set()
    for manager in managers:
        qp_id = (manager.qwenpaw_agent_id or manager.id or "").strip()
        if qp_id:
            ids.add(qp_id)
    return ids


def should_exclude_worker(
    agent_id: str,
    manager_ids: set[str],
    *,
    include_managers: bool = False,
    include_builtin: bool = False,
) -> bool:
    if not include_managers and agent_id in manager_ids:
        return True
    if not include_builtin and is_builtin_agent(agent_id):
        return True
    return False


def filter_worker_agents(
    items: list[CopawAgentListItem],
    manager_ids: set[str],
    *,
    include_managers: bool = False,
    include_builtin: bool = False,
) -> list[CopawAgentListItem]:
    return [
        item
        for item in items
        if not should_exclude_worker(
            item.id,
            manager_ids,
            include_managers=include_managers,
            include_builtin=include_builtin,
        )
    ]


def filter_manager_agents(
    items: list[CopawAgentListItem],
    manager_ids: set[str],
) -> list[CopawAgentListItem]:
    return [item for item in items if item.id in manager_ids]


def resolve_workspace_dir(item: CopawAgentListItem, workspace_root: Path) -> Path:
    if item.workspace_dir.strip():
        return Path(item.workspace_dir)
    return workspace_root / item.id
