from __future__ import annotations

from pydantic import BaseModel, Field

from linli_workbench.domain.workflow_routing import parse_routing_condition
from linli_workbench.domain.workflow_spec import WorkflowNode, WorkflowSpec, node_has_business_data_access
from linli_workbench.persistence.records import EventRecord
from linli_workbench.services.agent_catalog_service import AgentCatalogService


def _description_has_protocol_routing_terms(description: str) -> bool:
    lowered = description.lower()
    if "handoff" in lowered:
        return True
    if "routing ==" in lowered or "routing==" in lowered:
        return True
    if "handoff.routing" in lowered:
        return True
    return False


class WorkflowValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class WorkflowSpecValidator:
    def __init__(self) -> None:
        self.agent_catalog = AgentCatalogService()

    async def validate_async(
        self,
        spec: WorkflowSpec,
        record: EventRecord,
    ) -> WorkflowValidationResult:
        result = self.validate(spec, record)
        if not result.valid:
            return result
        data_errors = await self._validate_node_data_access_async(spec, record)
        if data_errors:
            result.errors.extend(data_errors)
            result.valid = False
        return result

    def validate(
        self,
        spec: WorkflowSpec,
        record: EventRecord,
    ) -> WorkflowValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        node_ids = [node.id for node in spec.nodes]
        node_id_set = set(node_ids)

        if not spec.nodes:
            errors.append("工作流至少需要一个节点")
        if len(node_ids) != len(node_id_set):
            errors.append("工作流节点 ID 不能重复")
        if spec.entry not in node_id_set:
            errors.append(f"入口节点 {spec.entry} 不存在")

        allowed_agent_ids = self._allowed_agent_ids(record)
        for node in spec.nodes:
            if node.kind == "agent":
                if not node.agent_id:
                    errors.append(f"业务节点 {node.id} 必须绑定数字员工")
                elif node.agent_id not in allowed_agent_ids:
                    errors.append(f"业务节点 {node.id} 绑定的数字员工 {node.agent_id} 不在本事件候选池内")
            elif node.agent_id:
                warnings.append(f"控制节点 {node.id} 将忽略 agent_id")

        outgoing: dict[str, list] = {node_id: [] for node_id in node_ids}
        normal_edges: list[tuple[str, str]] = []
        for edge in spec.edges:
            if edge.from_node not in node_id_set:
                errors.append(f"边起点 {edge.from_node} 不存在")
            if edge.to not in node_id_set:
                errors.append(f"边终点 {edge.to} 不存在")
            if edge.from_node in node_id_set:
                outgoing.setdefault(edge.from_node, []).append(edge)
            if edge.kind == "condition" and not edge.condition:
                errors.append(f"条件边 {edge.from_node}->{edge.to} 缺少 condition")
            elif edge.kind == "condition":
                if parse_routing_condition(edge.condition) is None:
                    errors.append(
                        f"条件边 {edge.from_node}->{edge.to} 必须使用 routing == 'pass'|"
                        f"'revise'|'escalate' 形式"
                    )
            if edge.kind == "rollback":
                if spec.security.max_rollback_count < 1:
                    errors.append("回退边要求 max_rollback_count 至少为 1")
            else:
                normal_edges.append((edge.from_node, edge.to))

        for from_node, edges_from in outgoing.items():
            if len(edges_from) <= 1:
                continue
            condition_edges = [e for e in edges_from if e.kind == "condition"]
            normal_out = [e for e in edges_from if e.kind == "normal"]
            if len(normal_out) > 1:
                errors.append(f"节点 {from_node} 的普通出边不能超过 1 条")
            if len(condition_edges) < 2:
                errors.append(f"节点 {from_node} 有多条出边时至少需要 2 条 condition 边")
            routing_values: list[str] = []
            for edge in condition_edges:
                value = parse_routing_condition(edge.condition or "")
                if value is None:
                    continue
                if value in routing_values:
                    errors.append(f"节点 {from_node} 的 condition 路由值 {value} 重复")
                routing_values.append(value)
            node = next((n for n in spec.nodes if n.id == from_node), None)
            if node and node.description and _description_has_protocol_routing_terms(node.description):
                warnings.append(
                    f"节点 {from_node} 的 description 含 handoff/routing 协议术语，"
                    "请改用业务语言描述各分支完成条件"
                )

        if self._has_cycle(normal_edges):
            errors.append("普通/条件边不能形成环；回退必须显式声明为 rollback")

        missing_required = [
            agent_id
            for agent_id in spec.security.required_agents
            if agent_id not in allowed_agent_ids
        ]
        if missing_required:
            errors.append(f"安全策略要求的数字员工不在候选池内：{', '.join(missing_required)}")

        return WorkflowValidationResult(valid=not errors, errors=errors, warnings=warnings)

    async def _validate_node_data_access_async(
        self,
        spec: WorkflowSpec,
        record: EventRecord,
    ) -> list[str]:
        errors: list[str] = []
        bound_data_source = record.data_source_id
        nodes_with_access = [
            node for node in spec.nodes if node.kind == "agent" and node_has_business_data_access(node)
        ]

        if not bound_data_source:
            for node in nodes_with_access:
                errors.append(
                    f"节点 {node.id} 声明了业务库读写权限，但事件未绑定业务数据库",
                )
            return errors

        if not nodes_with_access:
            return errors

        from linli_workbench.services.business_data.schema.registry import SchemaRegistry

        try:
            schema = await SchemaRegistry().load(bound_data_source)
        except Exception as exc:
            errors.append(f"无法加载事件绑定的业务数据库 {bound_data_source}：{exc}")
            return errors

        allowed_reads = schema.allowed_data_reads()
        allowed_writes = schema.allowed_operations()
        for node in nodes_with_access:
            errors.extend(
                self._validate_single_node_data_access(
                    node,
                    allowed_reads=allowed_reads,
                    allowed_writes=allowed_writes,
                )
            )
        return errors

    def _validate_single_node_data_access(
        self,
        node: WorkflowNode,
        *,
        allowed_reads: frozenset[str],
        allowed_writes: frozenset[str],
    ) -> list[str]:
        errors: list[str] = []
        for ref in node.allowed_read_refs:
            if ref not in allowed_reads:
                errors.append(f"节点 {node.id} 的可读 ref {ref} 不在数据源 Schema 内")
        for operation in node.allowed_write_operations:
            if operation not in allowed_writes:
                errors.append(f"节点 {node.id} 的可写 operation {operation} 不在数据源 Schema 内")
        return errors

    def _allowed_agent_ids(self, record: EventRecord) -> set[str]:
        if not record.candidate_agent_ids:
            allowed: set[str] = set()
            for agent in self.agent_catalog.list_agents():
                allowed.add(agent.id)
                if agent.qwenpaw_agent_id:
                    allowed.add(agent.qwenpaw_agent_id)
            return allowed
        allowed: set[str] = set(record.candidate_agent_ids)
        for agent_id in record.candidate_agent_ids:
            agent = self.agent_catalog.get_by_id(agent_id)
            if agent and agent.qwenpaw_agent_id:
                allowed.add(agent.qwenpaw_agent_id)
        return allowed

    def _has_cycle(self, edges: list[tuple[str, str]]) -> bool:
        graph: dict[str, list[str]] = {}
        for source, target in edges:
            graph.setdefault(source, []).append(target)

        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(node_id: str) -> bool:
            if node_id in visiting:
                return True
            if node_id in visited:
                return False
            visiting.add(node_id)
            for next_id in graph.get(node_id, []):
                if visit(next_id):
                    return True
            visiting.remove(node_id)
            visited.add(node_id)
            return False

        return any(visit(node_id) for node_id in list(graph))
