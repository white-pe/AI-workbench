from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from linli_workbench.core.exceptions import AppError
from linli_workbench.schemas.data_source import (
    SchemaFieldDef,
    SchemaTableDef,
)


def validate_row_payload(table: SchemaTableDef, fields: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(fields, dict):
        raise AppError("payload.fields 须为对象", status_code=422)

    normalized: dict[str, Any] = {}
    field_map = {field.key: field for field in table.fields}

    for field in table.fields:
        if field.required and field.key not in fields:
            raise AppError(f"缺少必填字段: {field.key}", status_code=422)

    for key, value in fields.items():
        if key not in field_map:
            raise AppError(f"未知字段: {key}", status_code=422)
        if value is None:
            if field_map[key].required:
                raise AppError(f"必填字段不可为空: {key}", status_code=422)
            continue
        normalized[key] = _coerce_field_value(field_map[key], value)

    return normalized


def _coerce_field_value(field: SchemaFieldDef, value: Any) -> Any:
    if field.type == "string":
        if not isinstance(value, str):
            raise AppError(f"字段 {field.key} 须为 string", status_code=422)
        return value
    if field.type == "text":
        if not isinstance(value, str):
            raise AppError(f"字段 {field.key} 须为 text", status_code=422)
        return value
    if field.type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AppError(f"字段 {field.key} 须为 number", status_code=422)
        return value
    if field.type == "decimal":
        try:
            return str(Decimal(str(value)))
        except (InvalidOperation, ValueError) as exc:
            raise AppError(f"字段 {field.key} 须为 decimal", status_code=422) from exc
    if field.type == "boolean":
        if not isinstance(value, bool):
            raise AppError(f"字段 {field.key} 须为 boolean", status_code=422)
        return value
    if field.type == "datetime":
        if not isinstance(value, str):
            raise AppError(f"字段 {field.key} 须为 datetime 字符串", status_code=422)
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise AppError(f"字段 {field.key} datetime 格式无效", status_code=422) from exc
        return value
    if field.type == "json":
        if not isinstance(value, (dict, list)):
            raise AppError(f"字段 {field.key} 须为 json 对象或数组", status_code=422)
        return value
    if field.type == "enum":
        if not isinstance(value, str):
            raise AppError(f"字段 {field.key} 须为 enum 字符串", status_code=422)
        allowed = field.enum_values or []
        if value not in allowed:
            raise AppError(
                f"字段 {field.key} 取值须在 {allowed} 内",
                status_code=422,
            )
        return value
    raise AppError(f"未知字段类型: {field.type}", status_code=422)
