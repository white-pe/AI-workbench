from __future__ import annotations

import re
from typing import Literal

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")

SchemaFieldType = Literal[
    "string",
    "text",
    "number",
    "decimal",
    "boolean",
    "datetime",
    "json",
    "enum",
]

DataSourceKind = Literal["managed", "external"]
ConnectionMode = Literal["shared", "dedicated"]


class SchemaFieldDef(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    key: str
    type: SchemaFieldType
    required: bool = False
    enum_values: list[str] | None = Field(default=None, alias="enumValues")
    description: str | None = Field(default=None, max_length=128)

    @field_validator("description", mode="before")
    @classmethod
    def _normalize_description(cls, value: Any) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def _validate_field(self) -> SchemaFieldDef:
        if not KEY_PATTERN.match(self.key):
            raise ValueError(f"字段 key 须为小写字母、数字或下划线: {self.key}")
        if self.type == "enum" and not self.enum_values:
            raise ValueError(f"enum 字段 {self.key} 须提供 enumValues")
        if self.type != "enum" and self.enum_values:
            raise ValueError(f"非 enum 字段 {self.key} 不可包含 enumValues")
        return self


class SchemaTableDef(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    key: str
    display_name: str = Field(alias="displayName")
    fields: list[SchemaFieldDef]

    @model_validator(mode="after")
    def _validate_table(self) -> SchemaTableDef:
        if not KEY_PATTERN.match(self.key):
            raise ValueError(f"表 key 须为小写字母、数字或下划线: {self.key}")
        if not self.fields:
            raise ValueError(f"表 {self.key} 至少需要一个字段")
        seen: set[str] = set()
        for field in self.fields:
            if field.key in seen:
                raise ValueError(f"表 {self.key} 字段 key 重复: {field.key}")
            seen.add(field.key)
        return self


class DataSourceSchemaDef(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    tables: list[SchemaTableDef]

    @model_validator(mode="after")
    def _validate_schema(self) -> DataSourceSchemaDef:
        if not self.tables:
            raise ValueError("schema 至少包含一张表")
        seen: set[str] = set()
        for table in self.tables:
            if table.key in seen:
                raise ValueError(f"表 key 重复: {table.key}")
            seen.add(table.key)
        return self

    def table_by_key(self, table_key: str) -> SchemaTableDef | None:
        for table in self.tables:
            if table.key == table_key:
                return table
        return None

    def write_operation(self, table_key: str) -> str:
        return f"schema.{table_key}.upsert"

    def read_ref(self, table_key: str) -> str:
        return f"schema.{table_key}"

    def allowed_operations(self) -> frozenset[str]:
        return frozenset(self.write_operation(table.key) for table in self.tables)

    def allowed_data_reads(self) -> frozenset[str]:
        return frozenset(self.read_ref(table.key) for table in self.tables)


class DataSourceSchemaCreate(DataSourceSchemaDef):
    pass


class DataSourceSchemaView(DataSourceSchemaDef):
    pass


class DataSourceSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    description: str | None = None
    kind: DataSourceKind = "managed"
    table_count: int = Field(alias="tableCount")
    connection_mode: ConnectionMode = Field(default="shared", alias="connectionMode")
    status: str = "active"


class DataSourceCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=500)
    schema_def: DataSourceSchemaCreate = Field(alias="schema")
    connection_mode: ConnectionMode = Field(default="shared", alias="connectionMode")
    kind: DataSourceKind = "managed"


class DataSourceDeleteImpact(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    bound_event_count: int = Field(alias="boundEventCount")


class WorkbenchCapabilities(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    business_data: bool = Field(alias="businessData")
