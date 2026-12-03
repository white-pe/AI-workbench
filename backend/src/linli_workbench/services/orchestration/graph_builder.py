from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from linli_workbench.domain.workflow_routing import evaluate as evaluate_routing_condition
from linli_workbench.domain.workflow_spec import WorkflowSpec, effective_workflow_edges
from linli_workbench.services.orchestration.types import GraphState


class GraphBuilderMixin:
    def _build_graph(self, spec: WorkflowSpec, start_node_id: str | None = None) -> StateGraph:
        graph: StateGraph = StateGraph(GraphState)

        for node in spec.nodes:
            graph.add_node(node.id, self._node_callable(node))

        graph.add_edge(START, start_node_id or spec.entry)

        outgoing = {node.id: [] for node in spec.nodes}
        for edge in effective_workflow_edges(spec):
            outgoing.setdefault(edge.from_node, []).append(edge)

        for node_id, edges in outgoing.items():
            if not edges:
                graph.add_edge(node_id, END)
                continue

            route_map = {edge.to: edge.to for edge in edges}
            route_map[END] = END
            graph.add_conditional_edges(
                node_id,
                self._route_callable(node_id, edges),
                route_map,
            )

        return graph

    def _route_callable(self, node_id: str, edges):
        def route(state: GraphState) -> str:
            output = state["outputs"].get(node_id, {})
            status = output.get("status")
            if status and status != "ok":
                return END
            for edge in edges:
                if edge.kind == "condition" and edge.condition:
                    if evaluate_routing_condition(edge.condition, output):
                        return edge.to
            for edge in edges:
                if edge.kind == "normal":
                    return edge.to
            return END

        return route

