"""Project WorkflowSpec topology for UI (edges + labels)."""

from __future__ import annotations

from linli_workbench.domain.workflow_routing import condition_label, parse_routing_condition
from linli_workbench.domain.workflow_spec import WorkflowSpec, effective_workflow_edges
from linli_workbench.schemas.workbench import WorkflowEdgeView


def build_workflow_edges(spec: WorkflowSpec) -> list[WorkflowEdgeView]:
    edges: list[WorkflowEdgeView] = []
    for edge in effective_workflow_edges(spec):
        condition = edge.condition
        label: str | None = None
        if edge.kind == "condition" and condition:
            label = condition_label(condition)
        elif edge.kind == "rollback":
            label = "回退"
        edges.append(
            WorkflowEdgeView(
                fromNodeId=edge.from_node,
                toNodeId=edge.to,
                kind=edge.kind,
                condition=condition,
                label=label,
            )
        )
    return edges


def main_path_targets(spec: WorkflowSpec) -> set[str]:
    """Nodes reached by pass routing or normal edges from entry (for layout hints)."""
    resolved_edges = effective_workflow_edges(spec)
    if not resolved_edges:
        return {node.id for node in spec.nodes if node.id != spec.entry}
    entry = spec.entry
    pass_targets: set[str] = set()
    for edge in resolved_edges:
        if edge.from_node != entry:
            continue
        if edge.kind == "normal":
            pass_targets.add(edge.to)
        elif edge.kind == "condition" and parse_routing_condition(edge.condition or "") == "pass":
            pass_targets.add(edge.to)
    return pass_targets
