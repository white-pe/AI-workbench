from __future__ import annotations

from fastapi import APIRouter

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.schemas.data_source import (
    DataSourceCreate,
    DataSourceDeleteImpact,
    DataSourceSchemaView,
    DataSourceSummary,
)
from linli_workbench.services.business_data.registry import DataSourceRegistry, require_business_data_enabled

router = APIRouter(prefix="/data-sources", tags=["data-sources"])


def _require_user_id() -> int:
    user_id = get_current_user_id()
    if user_id is None:
        raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)
    return user_id


@router.get("", response_model=list[DataSourceSummary], response_model_by_alias=True)
async def list_data_sources() -> list[DataSourceSummary]:
    require_business_data_enabled()
    return await DataSourceRegistry().list_visible(_require_user_id())


@router.post("", response_model=DataSourceSummary, status_code=201, response_model_by_alias=True)
async def create_data_source(body: DataSourceCreate) -> DataSourceSummary:
    require_business_data_enabled()
    return await DataSourceRegistry().create(_require_user_id(), body)


@router.get("/{data_source_id}", response_model=DataSourceSummary, response_model_by_alias=True)
async def get_data_source(data_source_id: str) -> DataSourceSummary:
    require_business_data_enabled()
    user_id = _require_user_id()
    return await DataSourceRegistry().require_accessible(data_source_id, user_id)


@router.get(
    "/{data_source_id}/schema",
    response_model=DataSourceSchemaView,
    response_model_by_alias=True,
)
async def get_data_source_schema(data_source_id: str) -> DataSourceSchemaView:
    require_business_data_enabled()
    user_id = _require_user_id()
    await DataSourceRegistry().require_accessible(data_source_id, user_id)
    schema = await DataSourceRegistry().get_schema(data_source_id)
    if schema is None:
        raise AppError("业务数据库不存在", status_code=404)
    return schema


@router.get(
    "/{data_source_id}/delete-impact",
    response_model=DataSourceDeleteImpact,
    response_model_by_alias=True,
)
async def get_data_source_delete_impact(data_source_id: str) -> DataSourceDeleteImpact:
    require_business_data_enabled()
    return await DataSourceRegistry().get_delete_impact(data_source_id, _require_user_id())


@router.delete("/{data_source_id}", status_code=204)
async def delete_data_source(data_source_id: str) -> None:
    require_business_data_enabled()
    await DataSourceRegistry().soft_delete(data_source_id, _require_user_id())
