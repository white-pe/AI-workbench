from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from sqlalchemy import select

from linli_workbench.core.exceptions import AppError
from linli_workbench.domain.business_write import BusinessWrite
from linli_workbench.domain.workflow_spec import WorkflowNode, node_has_business_data_access
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.records import EventRecord
from linli_workbench.services.business_data.registry import DataSourceRegistry, require_business_data_enabled
from linli_workbench.services.business_data.operations import schema_generic
from linli_workbench.services.business_data.schema.registry import SchemaRegistry


def _table_keys_for_node_access(node: WorkflowNode) -> set[str]:
    keys: set[str] = set()
    for ref in node.allowed_read_refs:
        if ref.startswith("schema."):
            keys.add(ref.removeprefix("schema."))
    for operation in node.allowed_write_operations:
        if operation.startswith("schema.") and operation.endswith(".upsert"):
            middle = operation.removeprefix("schema.").removesuffix(".upsert")
            if middle:
                keys.add(middle)
    return keys


def filter_schema_context_for_node(
    context: dict[str, Any],
    node: WorkflowNode,
) -> dict[str, Any] | None:
    if not node_has_business_data_access(node):
        return None

    allowed_reads = set(node.allowed_read_refs)
    allowed_writes = set(node.allowed_write_operations)
    allowed_table_keys = _table_keys_for_node_access(node)

    hints = context.get("workflowHints")
    filtered_hints: dict[str, object] = {}
    if isinstance(hints, dict):
        ops = hints.get("allowedOperations")
        if isinstance(ops, list):
            filtered_hints["allowedOperations"] = [
                op for op in ops if str(op) in allowed_writes
            ]
        reads = hints.get("dataReads")
        if isinstance(reads, list):
            filtered_reads: list[dict[str, str]] = []
            for item in reads:
                if isinstance(item, dict):
                    ref = item.get("ref")
                    if ref and str(ref) in allowed_reads:
                        filtered_reads.append(
                            {
                                "ref": str(ref),
                                "description": str(item.get("description") or ""),
                            }
                        )
            filtered_hints["dataReads"] = filtered_reads

    tables = context.get("schemaTables")
    filtered_tables: list[dict[str, object]] = []
    if isinstance(tables, list):
        for table in tables:
            if isinstance(table, dict) and table.get("key") in allowed_table_keys:
                filtered_tables.append(table)

    source = context.get("dataSource")
    if not isinstance(source, dict):
        return None

    return {
        "dataSource": source,
        "schemaTables": filtered_tables,
        "workflowHints": filtered_hints,
    }


@dataclass
class CommitWritesResult:
    result_refs: dict[str, Any]
    merged_structured: dict[str, Any]


class BusinessDataService:
    def __init__(self) -> None:
        self.registry = DataSourceRegistry()
        self.schema_registry = SchemaRegistry()

    async def commit_writes(
        self,
        record: EventRecord,
        *,
        node: WorkflowNode,
        run_id: str | None,
        writes: list[BusinessWrite],
        user_id: int | None,
    ) -> CommitWritesResult | None:
        if not writes:
            return None
        require_business_data_enabled()
        if not record.data_source_id:
            return None

        merged_refs: dict[str, Any] = {}
        merged_structured: dict[str, Any] = {}

        platform_factory = get_async_session_factory()
        schema = await self.schema_registry.load(record.data_source_id)
        registered_ops = schema.allowed_operations()

        for write in writes:
            if not node_has_business_data_access(node):
                raise AppError(f"节点 {node.id} 未授权业务数据库访问", status_code=422)
            if write.operation not in node.allowed_write_operations:
                raise AppError(
                    f"节点 {node.id} 未授权写操作 {write.operation}",
                    status_code=422,
                )
            if write.operation not in registered_ops:
                raise AppError(f"未注册的业务写操作: {write.operation}", status_code=422)
            if write.data_source_id != record.data_source_id:
                raise AppError("businessWrites.dataSourceId 与事件绑定不一致", status_code=422)
            if user_id is not None:
                await self.registry.require_accessible(write.data_source_id, user_id)

            async with platform_factory() as platform_session:
                existing = (
                    await platform_session.execute(
                        select(m.BusinessWriteLogRow).where(
                            m.BusinessWriteLogRow.event_id == record.summary.id,
                            m.BusinessWriteLogRow.idempotency_key == write.idempotency_key,
                        )
                    )
                ).scalar_one_or_none()
                if existing is not None and existing.status == "ok" and existing.result_refs:
                    merged_refs.update(existing.result_refs)
                    continue

            try:
                async with platform_factory() as write_session:
                    async with write_session.begin():
                        refs = await schema_generic.handle_write(
                            write_session,
                            schema=schema,
                            data_source_id=write.data_source_id,
                            operation=write.operation,
                            payload=write.payload,
                        )
            except AppError:
                raise
            except Exception as exc:
                log_id = f"bwl-{uuid4().hex[:10]}"
                async with platform_factory() as platform_session:
                    async with platform_session.begin():
                        platform_session.add(
                            m.BusinessWriteLogRow(
                                id=log_id,
                                event_id=record.summary.id,
                                node_id=node.id,
                                run_id=run_id,
                                data_source_id=write.data_source_id,
                                operation=write.operation,
                                idempotency_key=write.idempotency_key,
                                status="failed",
                                error=str(exc),
                            )
                        )
                raise AppError(f"业务写回失败: {exc}", status_code=422) from exc

            log_id = f"bwl-{uuid4().hex[:10]}"
            async with platform_factory() as platform_session:
                async with platform_session.begin():
                    platform_session.add(
                        m.BusinessWriteLogRow(
                            id=log_id,
                            event_id=record.summary.id,
                            node_id=node.id,
                            run_id=run_id,
                            data_source_id=write.data_source_id,
                            operation=write.operation,
                            idempotency_key=write.idempotency_key,
                            status="ok",
                            result_refs=refs,
                        )
                    )
            merged_refs.update(refs)

        if merged_refs:
            merged_structured["businessRecord"] = merged_refs
        return CommitWritesResult(result_refs=merged_refs, merged_structured=merged_structured)

    async def load_schema_context(
        self,
        record: EventRecord,
        *,
        node: WorkflowNode | None = None,
    ) -> dict[str, Any] | None:
        if not record.data_source_id:
            return None
        if node is not None and not node_has_business_data_access(node):
            return None
        require_business_data_enabled()
        summary = await self.registry.get(record.data_source_id)
        if summary is None:
            return None
        schema = await self.schema_registry.load(record.data_source_id)
        full_context = {
            "dataSource": {
                "id": summary.id,
                "name": summary.name,
                "tableCount": summary.table_count,
            },
            "schemaTables": self.schema_registry.table_summaries(schema),
            "workflowHints": self.schema_registry.workflow_hints(schema),
        }
        if node is None:
            return full_context
        return filter_schema_context_for_node(full_context, node)

    async def load_manager_business_context(self, record: EventRecord) -> dict[str, Any] | None:
        """Full schema summary for Manager planning (not filtered by node)."""
        if not record.data_source_id:
            return None
        context = await self.load_schema_context(record)
        if context is None:
            return None
        context = dict(context)
        context["dataSource"] = {
            **context["dataSource"],
            "binding": "event",
        }
        return context
