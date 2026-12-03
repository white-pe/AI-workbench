from __future__ import annotations

from linli_workbench.core.exceptions import AppError
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.persistence.manager_repository import JsonFileManagerRepository
from linli_workbench.schemas.agent import ManagerCatalogItem
from linli_workbench.services.catalog_entitlement_service import CatalogEntitlementService


class ManagerCatalogService:
    def __init__(self, repository: JsonFileManagerRepository | None = None) -> None:
        self.repository = repository or JsonFileManagerRepository()

    def list_managers(self) -> list[ManagerCatalogItem]:
        return self.repository.load_all()

    def list_managers_for_user(
        self,
        user_id: int,
        *,
        allowed: set[str] | None = None,
    ) -> list[ManagerCatalogItem]:
        if allowed is None:
            allowed = run_async(CatalogEntitlementService().allowed_manager_ids(user_id))
        managers = self.list_managers()
        if allowed is None:
            return managers
        return [manager for manager in managers if manager.id in allowed]

    def get_by_id(self, manager_id: str) -> ManagerCatalogItem | None:
        return next((m for m in self.repository.load_all() if m.id == manager_id), None)

    def get_default(self) -> ManagerCatalogItem:
        managers = self.repository.load_all()
        manager = next((m for m in managers if m.selectable), None) or (managers[0] if managers else None)
        if manager is None:
            raise AppError("没有可用的 Manager", status_code=422)
        return manager

    def require_selectable(
        self,
        manager_id: str | None,
        *,
        allowed: set[str] | None = None,
    ) -> ManagerCatalogItem:
        if not manager_id:
            raise AppError("请先选择一个 Manager", status_code=422)
        if allowed is not None and manager_id not in allowed:
            manager = self.get_by_id(manager_id)
            label = manager.name if manager is not None else manager_id
            raise AppError(f"无权选择 Manager {label}", status_code=422)
        manager = self.get_by_id(manager_id)
        if manager is None:
            raise AppError(f"Manager {manager_id} 不存在", status_code=422)
        if not manager.selectable:
            raise AppError(f"{manager.name} 当前不可选", status_code=422)
        return manager

    def resolve_for_event(self, manager_id: str | None) -> ManagerCatalogItem:
        if manager_id:
            manager = self.get_by_id(manager_id)
            if manager is not None:
                return manager
        return self.get_default()
