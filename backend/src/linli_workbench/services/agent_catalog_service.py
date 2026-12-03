from __future__ import annotations

from linli_workbench.core.exceptions import AppError
from linli_workbench.persistence.agent_repository import JsonFileAgentRepository
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.schemas.agent import AgentCatalogItem
from linli_workbench.services.catalog_entitlement_service import CatalogEntitlementService


class AgentCatalogService:
    def __init__(self, repository: JsonFileAgentRepository | None = None) -> None:
        self.repository = repository or JsonFileAgentRepository()

    def list_agents(self) -> list[AgentCatalogItem]:
        return self.repository.load_all()

    def list_agents_for_user(
        self,
        user_id: int,
        *,
        allowed: set[str] | None = None,
    ) -> list[AgentCatalogItem]:
        if allowed is None:
            allowed = run_async(CatalogEntitlementService().allowed_agent_ids(user_id))
        agents = self.list_agents()
        if allowed is None:
            return agents
        return [agent for agent in agents if agent.id in allowed]

    def get_by_id(self, agent_id: str) -> AgentCatalogItem | None:
        return next((a for a in self.repository.load_all() if a.id == agent_id), None)

    def require_selectable(
        self,
        agent_ids: list[str],
        *,
        allowed: set[str] | None = None,
    ) -> list[AgentCatalogItem]:
        if not agent_ids:
            raise AppError("请至少选择一名数字员工", status_code=422)
        catalog = {a.id: a for a in self.repository.load_all()}
        selected: list[AgentCatalogItem] = []
        for aid in agent_ids:
            if allowed is not None and aid not in allowed:
                agent = catalog.get(aid)
                label = agent.name if agent is not None else aid
                raise AppError(f"无权选择数字员工 {label}", status_code=422)
            agent = catalog.get(aid)
            if agent is None:
                raise AppError(f"数字员工 {aid} 不存在", status_code=422)
            if not agent.selectable:
                raise AppError(f"{agent.name} 当前不可选", status_code=422)
            selected.append(agent)
        return selected
