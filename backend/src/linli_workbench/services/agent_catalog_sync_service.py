from __future__ import annotations

import logging

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AgentInvocationError
from linli_workbench.integrations.copaw_agent_filters import (
    filter_worker_agents,
    manager_qwenpaw_ids,
)
from linli_workbench.integrations.qwenpaw import CopawAgentListItem, QwenPawClient
from linli_workbench.observability.metrics import alerts, metrics
from linli_workbench.persistence.agent_repository import JsonFileAgentRepository
from linli_workbench.persistence.manager_repository import JsonFileManagerRepository
from linli_workbench.schemas.agent import AgentCatalogItem

logger = logging.getLogger(__name__)


def _describe_sync_error(exc: BaseException) -> str:
    if isinstance(exc, AgentInvocationError):
        return exc.message
    message = str(exc).strip()
    if message:
        return f"{type(exc).__name__}: {message}"
    return f"{type(exc).__name__}({exc!r})"

TAG_PREFIXES = (
    "产品部",
    "研发部",
    "销售部",
    "行政部",
    "市场部",
    "大连泛和",
    "中联泛和",
    "泛和",
)

DESCRIPTION_MAX_LEN = 280


def _sanitize_description(description: str | None) -> str | None:
    if not description:
        return None
    text = description.split(" | ", 1)[0].strip()
    if not text:
        return None
    if len(text) > DESCRIPTION_MAX_LEN:
        return text[:DESCRIPTION_MAX_LEN].rstrip() + "…"
    return text


def _derive_tag(name: str) -> str:
    for prefix in TAG_PREFIXES:
        if name.startswith(prefix):
            return prefix
    if "-" in name:
        return name.split("-", 1)[0]
    if "——" in name:
        return name.split("——", 1)[0]
    return "通用"


def _derive_role(name: str) -> str:
    if "-" in name:
        part = name.split("-", 1)[1].strip()
        if part:
            return part
    if "——" in name:
        parts = name.split("——")
        if len(parts) > 1 and parts[-1].strip():
            return parts[-1].strip()
    return "数字员工"


def _map_copaw_agent(item: CopawAgentListItem) -> AgentCatalogItem:
    enabled = item.enabled
    return AgentCatalogItem(
        id=item.id,
        name=item.name,
        role=_derive_role(item.name),
        tag=_derive_tag(item.name),
        description=_sanitize_description(item.description),
        status="online" if enabled else "offline",
        statusLabel="在线" if enabled else "离线",
        selectable=enabled,
        qwenpaw_agent_id=item.id,
    )


class AgentCatalogSyncService:
    def __init__(
        self,
        agent_repository: JsonFileAgentRepository | None = None,
        manager_repository: JsonFileManagerRepository | None = None,
        copaw_client: QwenPawClient | None = None,
    ) -> None:
        self.agent_repository = agent_repository or JsonFileAgentRepository()
        self.manager_repository = manager_repository or JsonFileManagerRepository()
        self.copaw_client = copaw_client or QwenPawClient()

    def _manager_qwenpaw_ids(self) -> set[str]:
        return manager_qwenpaw_ids(manager_repository=self.manager_repository)

    async def sync_from_copaw(self) -> int | None:
        settings = get_settings()
        if not settings.qwenpaw_enabled:
            logger.debug("CoPaw 智能体目录同步跳过：未配置 QWENPAW_BASE_URL")
            return None

        base_url = settings.qwenpaw_base_url
        agents_file = self.agent_repository.agents_file
        logger.info("开始 CoPaw 智能体目录同步 base_url=%s target=%s", base_url, agents_file)
        try:
            raw_items = await self.copaw_client.list_agents()
            manager_ids = self._manager_qwenpaw_ids()
            workers = filter_worker_agents(raw_items, manager_ids, include_builtin=True)
            excluded = len(raw_items) - len(workers)
            logger.info(
                "CoPaw 智能体列表已解析 total=%d workers=%d excluded=%d manager_ids=%s",
                len(raw_items),
                len(workers),
                excluded,
                sorted(manager_ids),
            )
            catalog = [_map_copaw_agent(item) for item in workers]
            self.agent_repository.save_all(catalog)
            logger.info(
                "CoPaw 智能体目录同步成功 count=%d online=%d target=%s",
                len(catalog),
                sum(1 for item in catalog if item.selectable),
                agents_file,
            )
            metrics.inc("agent_catalog.sync.total", status="ok")
            metrics.set_gauge("agent_catalog.items", len(catalog))
            metrics.set_gauge("agent_catalog.items", sum(1 for item in catalog if item.selectable), status="online")
            return len(catalog)
        except Exception as exc:
            description = _describe_sync_error(exc)
            metrics.inc("agent_catalog.sync.total", status="failed")
            alerts.emit(
                "agent_catalog_sync_failed",
                "CoPaw 智能体目录同步失败",
                severity="critical",
                baseUrl=base_url,
                error=description[:500],
            )
            logger.error(
                "CoPaw 智能体目录同步失败 base_url=%s target=%s error=%s",
                base_url,
                agents_file,
                description,
                exc_info=True,
            )
            return None
