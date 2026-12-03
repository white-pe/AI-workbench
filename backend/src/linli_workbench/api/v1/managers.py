from fastapi import APIRouter

from linli_workbench.api.deps import require_user_id
from linli_workbench.schemas.agent import ManagerCatalogItem
from linli_workbench.services.manager_catalog_service import ManagerCatalogService

router = APIRouter(prefix="/managers", tags=["managers"])


@router.get("", response_model=list[ManagerCatalogItem])
async def list_managers() -> list[ManagerCatalogItem]:
    user_id = require_user_id()
    return ManagerCatalogService().list_managers_for_user(user_id)
