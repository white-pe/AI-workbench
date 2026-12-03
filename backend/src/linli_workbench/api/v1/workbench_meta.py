from __future__ import annotations

from fastapi import APIRouter

from linli_workbench.core.config import get_settings
from linli_workbench.schemas.data_source import WorkbenchCapabilities

router = APIRouter(prefix="/workbench", tags=["workbench"])


@router.get("/capabilities", response_model=WorkbenchCapabilities, response_model_by_alias=True)
async def get_capabilities() -> WorkbenchCapabilities:
    return WorkbenchCapabilities(businessData=get_settings().business_data_enabled)
