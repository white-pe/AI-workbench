from __future__ import annotations

from uuid import uuid4

from sqlalchemy import func, select

from linli_workbench.core.config import get_settings
from linli_workbench.core.exceptions import AppError
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.schemas.data_source import (
    DataSourceCreate,
    DataSourceDeleteImpact,
    DataSourceSchemaView,
    DataSourceSummary,
)
from linli_workbench.schemas.data_source import DataSourceSchemaDef


def _row_to_summary(row: m.DataSourceRow) -> DataSourceSummary:
    return DataSourceSummary(
        id=row.id,
        name=row.name,
        description=row.description,
        kind=row.kind,  # type: ignore[arg-type]
        table_count=row.table_count,
        connection_mode=row.connection_mode,  # type: ignore[arg-type]
        status=row.status,
    )


class DataSourceRegistry:
    async def list_visible(self, user_id: int) -> list[DataSourceSummary]:
        factory = get_async_session_factory()
        async with factory() as session:
            stmt = (
                select(m.DataSourceRow)
                .where(m.DataSourceRow.created_by_user_id == user_id)
                .where(m.DataSourceRow.status == "active")
                .order_by(m.DataSourceRow.name.asc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [_row_to_summary(row) for row in rows]

    async def get(self, data_source_id: str) -> DataSourceSummary | None:
        factory = get_async_session_factory()
        async with factory() as session:
            row = await session.get(m.DataSourceRow, data_source_id)
            if row is None or row.status != "active":
                return None
            return _row_to_summary(row)

    async def get_schema(self, data_source_id: str) -> DataSourceSchemaView | None:
        factory = get_async_session_factory()
        async with factory() as session:
            row = await session.get(m.DataSourceRow, data_source_id)
            if row is None or row.status != "active":
                return None
            return DataSourceSchemaView.model_validate(row.schema_json)

    async def create(self, user_id: int, body: DataSourceCreate) -> DataSourceSummary:
        if body.kind == "external":
            raise AppError("外部数据源尚未开放", status_code=501)
        if body.connection_mode == "dedicated":
            raise AppError("独立物理库将在后续版本提供", status_code=501)

        schema = DataSourceSchemaDef.model_validate(body.schema_def.model_dump(by_alias=True))
        schema_json = schema.model_dump(by_alias=True)

        row = m.DataSourceRow(
            id=f"ds-{uuid4().hex[:12]}",
            name=body.name.strip(),
            description=(body.description or "").strip() or None,
            kind=body.kind,
            schema_json=schema_json,
            table_count=len(schema.tables),
            created_by_user_id=user_id,
            connection_mode=body.connection_mode,
            status="active",
        )
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                session.add(row)
        return _row_to_summary(row)

    async def require_accessible(
        self,
        data_source_id: str,
        user_id: int,
    ) -> DataSourceSummary:
        summary = await self.get(data_source_id)
        if summary is None:
            raise AppError("业务数据库不存在", status_code=404)
        factory = get_async_session_factory()
        async with factory() as session:
            row = await session.get(m.DataSourceRow, data_source_id)
            if row is None or row.created_by_user_id != user_id:
                raise AppError("无权使用该业务数据库", status_code=403)
        return summary

    async def count_bound_events(self, data_source_id: str) -> int:
        factory = get_async_session_factory()
        async with factory() as session:
            stmt = (
                select(func.count())
                .select_from(m.EventRow)
                .where(m.EventRow.data_source_id == data_source_id)
            )
            return int((await session.execute(stmt)).scalar_one())

    async def get_delete_impact(
        self,
        data_source_id: str,
        user_id: int,
    ) -> DataSourceDeleteImpact:
        await self.require_accessible(data_source_id, user_id)
        bound = await self.count_bound_events(data_source_id)
        return DataSourceDeleteImpact(bound_event_count=bound)

    async def soft_delete(self, data_source_id: str, user_id: int) -> None:
        await self.require_accessible(data_source_id, user_id)
        factory = get_async_session_factory()
        async with factory() as session:
            async with session.begin():
                row = await session.get(m.DataSourceRow, data_source_id)
                if row is None:
                    raise AppError("业务数据库不存在", status_code=404)
                row.status = "deleted"


def require_business_data_enabled() -> None:
    if not get_settings().business_data_enabled:
        raise AppError("业务数据库功能需要 MySQL 事件存储（DATABASE_URL）", status_code=503)
