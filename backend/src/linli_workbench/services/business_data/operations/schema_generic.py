from __future__ import annotations

import re
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select

from linli_workbench.core.exceptions import AppError
from linli_workbench.persistence.db import models as m
from linli_workbench.schemas.data_source import DataSourceSchemaDef
from linli_workbench.services.business_data.schema.validator import validate_row_payload

WRITE_OPERATION_RE = re.compile(r"^schema\.([a-z][a-z0-9_]*)\.upsert$")
READ_REF_RE = re.compile(r"^schema\.([a-z][a-z0-9_]*)$")

DEFAULT_READ_LIMIT = 20
MAX_READ_LIMIT = 100


def normalize_read_pagination(*, limit: int | None, offset: int | None) -> tuple[int, int]:
    resolved_limit = DEFAULT_READ_LIMIT if limit is None else limit
    resolved_offset = 0 if offset is None else offset
    if resolved_limit < 1 or resolved_limit > MAX_READ_LIMIT:
        raise AppError(f"limit 须在 1–{MAX_READ_LIMIT} 之间", status_code=422)
    if resolved_offset < 0:
        raise AppError("offset 不能为负数", status_code=422)
    return resolved_limit, resolved_offset


def parse_write_operation(operation: str) -> str | None:
    match = WRITE_OPERATION_RE.match(operation)
    return match.group(1) if match else None


def parse_read_ref(ref: str) -> str | None:
    match = READ_REF_RE.match(ref)
    return match.group(1) if match else None


def is_schema_write_operation(operation: str) -> bool:
    return parse_write_operation(operation) is not None


def is_schema_data_read(ref: str) -> bool:
    return parse_read_ref(ref) is not None


async def upsert_record(
    session,
    *,
    schema: DataSourceSchemaDef,
    data_source_id: str,
    table_key: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    table = schema.table_by_key(table_key)
    if table is None:
        raise AppError(f"未知表: {table_key}", status_code=422)

    row_key = payload.get("rowKey") or payload.get("row_key")
    if not isinstance(row_key, str) or not row_key.strip():
        raise AppError("payload.rowKey 必填", status_code=422)
    row_key = row_key.strip()

    raw_fields = payload.get("fields") or {}
    if not isinstance(raw_fields, dict):
        raise AppError("payload.fields 须为对象", status_code=422)

    stmt = select(m.SchemaRecordRow).where(
        m.SchemaRecordRow.data_source_id == data_source_id,
        m.SchemaRecordRow.table_key == table_key,
        m.SchemaRecordRow.row_key == row_key,
    )
    existing = (await session.execute(stmt)).scalar_one_or_none()

    merge_base: dict[str, Any] = {}
    if existing is not None and isinstance(existing.payload, dict):
        merge_base = dict(existing.payload)
    fields = validate_row_payload(table, {**merge_base, **raw_fields})

    version = 1
    if existing is None:
        record_id = f"bsr-{uuid4().hex[:12]}"
        session.add(
            m.SchemaRecordRow(
                id=record_id,
                data_source_id=data_source_id,
                table_key=table_key,
                row_key=row_key,
                payload=fields,
                version=version,
            )
        )
    else:
        record_id = existing.id
        version = (existing.version or 1) + 1
        existing.payload = fields
        existing.version = version

    return {
        "recordId": record_id,
        "tableKey": table_key,
        "rowKey": row_key,
        "version": version,
    }


async def read_records(
    session,
    *,
    data_source_id: str,
    table_key: str,
    limit: int = DEFAULT_READ_LIMIT,
    offset: int = 0,
) -> dict[str, Any]:
    limit, offset = normalize_read_pagination(limit=limit, offset=offset)
    base_filter = (
        m.SchemaRecordRow.data_source_id == data_source_id,
        m.SchemaRecordRow.table_key == table_key,
    )
    total = (
        await session.execute(
            select(func.count())
            .select_from(m.SchemaRecordRow)
            .where(*base_filter)
        )
    ).scalar_one()
    stmt = (
        select(m.SchemaRecordRow)
        .where(*base_filter)
        .order_by(m.SchemaRecordRow.row_key.asc())
        .limit(limit)
        .offset(offset)
    )
    rows = (await session.execute(stmt)).scalars().all()
    returned = len(rows)
    return {
        "tableKey": table_key,
        "rows": [
            {
                "rowKey": row.row_key,
                "fields": row.payload,
                "version": row.version,
            }
            for row in rows
        ],
        "pagination": {
            "limit": limit,
            "offset": offset,
            "returned": returned,
            "total": total,
            "hasMore": offset + returned < total,
        },
    }


async def handle_write(
    session,
    *,
    schema: DataSourceSchemaDef,
    data_source_id: str,
    operation: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    table_key = parse_write_operation(operation)
    if table_key is None:
        raise AppError(f"未支持的写操作: {operation}", status_code=422)
    return await upsert_record(
        session,
        schema=schema,
        data_source_id=data_source_id,
        table_key=table_key,
        payload=payload,
    )


async def handle_read(
    session,
    *,
    data_source_id: str,
    ref: str,
    limit: int = DEFAULT_READ_LIMIT,
    offset: int = 0,
) -> dict[str, Any] | None:
    table_key = parse_read_ref(ref)
    if table_key is None:
        return None
    return await read_records(
        session,
        data_source_id=data_source_id,
        table_key=table_key,
        limit=limit,
        offset=offset,
    )
