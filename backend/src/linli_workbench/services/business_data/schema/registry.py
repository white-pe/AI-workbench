from __future__ import annotations

from linli_workbench.core.exceptions import AppError
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.schemas.data_source import DataSourceSchemaDef


class SchemaRegistry:
    async def load(self, data_source_id: str) -> DataSourceSchemaDef:
        factory = get_async_session_factory()
        async with factory() as session:
            row = await session.get(m.DataSourceRow, data_source_id)
            if row is None or row.status != "active":
                raise AppError("业务数据库不存在", status_code=404)
            return DataSourceSchemaDef.model_validate(row.schema_json)

    async def operations_for(self, data_source_id: str) -> frozenset[str]:
        schema = await self.load(data_source_id)
        return schema.allowed_operations()

    async def data_reads_for(self, data_source_id: str) -> frozenset[str]:
        schema = await self.load(data_source_id)
        return schema.allowed_data_reads()

    def table_summaries(self, schema: DataSourceSchemaDef) -> list[dict[str, object]]:
        summaries: list[dict[str, object]] = []
        for table in schema.tables:
            summaries.append(
                {
                    "key": table.key,
                    "displayName": table.display_name,
                    "fields": [
                        {
                            "key": field.key,
                            "type": field.type,
                            "required": field.required,
                            **(
                                {"enumValues": field.enum_values}
                                if field.enum_values
                                else {}
                            ),
                            **(
                                {"description": field.description}
                                if field.description
                                else {}
                            ),
                        }
                        for field in table.fields
                    ],
                }
            )
        return summaries

    def workflow_hints(self, schema: DataSourceSchemaDef) -> dict[str, object]:
        return {
            "allowedOperations": sorted(schema.allowed_operations()),
            "dataReads": [
                {
                    "ref": schema.read_ref(table.key),
                    "description": f"读取表 {table.display_name}（{table.key}）的全部记录",
                }
                for table in schema.tables
            ],
        }
