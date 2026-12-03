from datetime import UTC, datetime

from fastapi import APIRouter

from linli_workbench.api.deps import require_user_id
from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError
from linli_workbench.schemas.agent import AgentCatalogItem, AgentCatalogSyncResponse
from linli_workbench.services.agent_catalog_service import AgentCatalogService
from linli_workbench.services.agent_catalog_sync_service import AgentCatalogSyncService

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentCatalogItem])
async def list_agents() -> list[AgentCatalogItem]:
    user_id = require_user_id()
    return AgentCatalogService().list_agents_for_user(user_id)


@router.post("/sync", response_model=AgentCatalogSyncResponse)
async def sync_agents_from_copaw() -> AgentCatalogSyncResponse:
    settings = get_settings()
    if settings.agent_backend == "agentscope":
        raise AppError("AgentScope 模式使用本地数字员工目录，无需同步 CoPaw", status_code=409)
    if not settings.qwenpaw_enabled:
        raise AppError("未配置 QWENPAW_BASE_URL，无法从 CoPaw 同步数字员工目录", status_code=503)

    count = await AgentCatalogSyncService().sync_from_copaw()
    if count is None:
        raise AppError("CoPaw 智能体目录同步失败", status_code=502)

    return AgentCatalogSyncResponse(
        synced=True,
        count=count,
        synced_at=datetime.now(UTC),
    )
