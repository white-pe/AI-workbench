from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select

from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.db.sync_bridge import run_async
from linli_workbench.persistence.records import EventRecord
from linli_workbench.persistence.workflow_dashboard_record import WorkflowDashboardRecord
from linli_workbench.services.agent_catalog_service import AgentCatalogService
from linli_workbench.services.manager_catalog_service import ManagerCatalogService


def _user_display_from_row(row: m.SysUserRow) -> str:
    if row.nick_name and row.nick_name.strip():
        return row.nick_name.strip()
    if row.user_name and row.user_name.strip():
        return row.user_name.strip()
    if row.user_id is not None:
        return f"用户{row.user_id}"
    return "未知用户"


class DashboardLabelResolver:
    """Resolve user / manager / agent ids to display names for dashboard breakdowns."""

    def __init__(self) -> None:
        self._user_labels: dict[str, str] = {}
        self._agent_by_id: dict[str, str] = {}
        self._agent_by_role_or_name: dict[str, str] = {}
        self._manager_by_id: dict[str, str] = {}
        self._load_catalogs()

    def _load_catalogs(self) -> None:
        for agent in AgentCatalogService().list_agents():
            self._agent_by_id[agent.id] = agent.name
            if agent.name:
                self._agent_by_role_or_name[agent.name] = agent.name
            if agent.role:
                self._agent_by_role_or_name[agent.role] = agent.name
        for manager in ManagerCatalogService().list_managers():
            self._manager_by_id[manager.id] = manager.name

    @classmethod
    def for_event_records(cls, records: Iterable[EventRecord]) -> DashboardLabelResolver:
        resolver = cls()
        user_ids: set[int] = set()
        for record in records:
            creator = record.created_by_user_id or record.summary.created_by_user_id
            if creator is not None:
                try:
                    user_ids.add(int(creator))
                except (TypeError, ValueError):
                    pass
        if user_ids:
            resolver._user_labels = run_async(_fetch_user_labels_async(user_ids))
        return resolver

    def user_label(self, user_key: str) -> str:
        if user_key == "unknown":
            return "未知创建者"
        return self._user_labels.get(user_key, f"用户 {user_key}")

    def manager_label(self, manager_id: str) -> str:
        if manager_id == "unassigned":
            return "未指定 Manager"
        return self._manager_by_id.get(manager_id, manager_id)

    def agent_label(self, key: str) -> str:
        if key == "unknown":
            return "未知数字员工"
        if key in self._agent_by_id:
            return self._agent_by_id[key]
        if key in self._agent_by_role_or_name:
            return self._agent_by_role_or_name[key]
        return key

    def node_failure_label(self, record: WorkflowDashboardRecord, node_id: str) -> str:
        for step in record.workflow:
            if step.nodeId == node_id:
                if step.agentId:
                    return self.agent_label(step.agentId)
                if step.role:
                    return self.agent_label(step.role)
                return step.title or node_id
        return node_id


async def _fetch_user_labels_async(user_ids: set[int]) -> dict[str, str]:
    if not user_ids:
        return {}
    factory = get_async_session_factory()
    if factory is None:
        return {str(uid): f"用户 {uid}" for uid in user_ids}
    try:
        async with factory() as session:
            result = await session.execute(
                select(m.SysUserRow).where(m.SysUserRow.user_id.in_(user_ids))
            )
            rows = result.scalars().all()
        labels: dict[str, str] = {}
        found: set[int] = set()
        for row in rows:
            if row.user_id is None:
                continue
            uid = int(row.user_id)
            found.add(uid)
            labels[str(uid)] = _user_display_from_row(row)
        for uid in user_ids:
            if uid not in found:
                labels[str(uid)] = f"用户 {uid}"
        return labels
    except Exception:
        return {str(uid): f"用户 {uid}" for uid in user_ids}
