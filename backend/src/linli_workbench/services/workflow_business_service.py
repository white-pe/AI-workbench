"""Agent-facing business read/write API for converter-pipeline worker nodes."""

from __future__ import annotations

from typing import Any

from linli_workbench.core.exceptions import AppError, ConflictError, NotFoundError
from linli_workbench.domain.business_write import BusinessWrite
from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.domain.workflow_spec import WorkflowNode, node_has_business_data_access
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.memory_store import get_store
from linli_workbench.persistence.records import EventRecord
from linli_workbench.services.business_data.manager_context import resolve_user_id_for_business_data
from linli_workbench.services.business_data.operations import schema_generic
from linli_workbench.services.business_data.registry import require_business_data_enabled
from linli_workbench.services.business_data.schema.registry import SchemaRegistry
from linli_workbench.services.business_data.service import BusinessDataService
from linli_workbench.services.event_access import require_visible_async


def _node_from_spec(record: EventRecord, node_id: str) -> WorkflowNode | None:
    if record.workflow_spec is None:
        return None
    for item in record.workflow_spec.nodes:
        if item.id == node_id:
            return item
    return None


def _active_run(record: EventRecord):
    return record.workflow_runs[-1] if record.workflow_runs else None


def _validate_executing_node(
    record: EventRecord,
    *,
    node_id: str,
    data_source_id: str,
) -> tuple[Any, WorkflowNode]:
    if record.lifecycle != EventLifecycle.EXECUTING:
        raise ConflictError(
            f"事件 lifecycle={record.lifecycle.value}，仅 executing 可访问业务库",
        )
    if not record.data_source_id:
        raise AppError("事件未绑定业务数据库", status_code=422)
    if data_source_id != record.data_source_id:
        raise AppError("dataSourceId 与事件绑定不一致", status_code=422)

    run = _active_run(record)
    if run is None:
        raise ConflictError("无活跃 workflow run")
    if run.current_node_id != node_id:
        raise ConflictError(
            f"当前执行节点为 {run.current_node_id or '（无）'}，与请求节点 {node_id} 不一致",
        )

    node = _node_from_spec(record, node_id)
    if node is None:
        raise NotFoundError(f"节点 {node_id} 不存在")
    return run, node


def _validate_node_business_acl(
    node: WorkflowNode,
    *,
    operation: str | None = None,
    ref: str | None = None,
) -> None:
    if not node_has_business_data_access(node):
        raise AppError(f"节点 {node.id} 未授权业务数据库访问", status_code=422)
    if operation is not None:
        if operation not in node.allowed_write_operations:
            raise AppError(
                f"节点 {node.id} 未授权写操作 {operation}",
                status_code=422,
            )
    if ref is not None:
        if ref not in node.allowed_read_refs:
            raise AppError(
                f"节点 {node.id} 未授权读引用 {ref}",
                status_code=422,
            )


class WorkflowBusinessService:
    async def commit_node_business_write(
        self,
        event_id: str,
        node_id: str,
        *,
        operation: str,
        data_source_id: str,
        idempotency_key: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        require_business_data_enabled()
        store = get_store()
        async with store.get_lock(event_id):
            record = await require_visible_async(event_id)
            run, node = _validate_executing_node(
                record,
                node_id=node_id,
                data_source_id=data_source_id,
            )
            _validate_node_business_acl(node, operation=operation)

            write = BusinessWrite(
                operation=operation,
                data_source_id=data_source_id,
                idempotency_key=idempotency_key,
                payload=payload or {},
            )
            user_id, _ = resolve_user_id_for_business_data(record)
            result = await BusinessDataService().commit_writes(
                record,
                node=node,
                run_id=run.run_id,
                writes=[write],
                user_id=user_id,
            )
            if result is None:
                raise AppError("写库未执行（无 writes 或数据源不可用）", status_code=422)
            return {
                "resultRefs": result.result_refs,
                "mergedStructured": result.merged_structured,
            }

    async def query_node_business_read(
        self,
        event_id: str,
        node_id: str,
        *,
        data_source_id: str,
        ref: str,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        require_business_data_enabled()
        schema_generic.normalize_read_pagination(limit=limit, offset=offset)
        store = get_store()
        async with store.get_lock(event_id):
            record = await require_visible_async(event_id)
            _run, node = _validate_executing_node(
                record,
                node_id=node_id,
                data_source_id=data_source_id,
            )
            _validate_node_business_acl(node, ref=ref)

            schema = await SchemaRegistry().load(data_source_id)
            if ref not in schema.allowed_data_reads():
                raise AppError(f"未注册的读引用: {ref}", status_code=422)

            factory = get_async_session_factory()
            async with factory() as session:
                data = await schema_generic.handle_read(
                    session,
                    data_source_id=data_source_id,
                    ref=ref,
                    limit=limit,
                    offset=offset,
                )
            if data is None:
                raise AppError(f"未注册的读引用: {ref}", status_code=422)
            return {"data": data}
