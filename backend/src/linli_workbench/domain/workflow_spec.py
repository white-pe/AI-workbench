from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


WorkflowNodeKind = Literal["agent", "control"]
WorkflowEdgeKind = Literal["normal", "condition", "rollback"]
WorkflowSpecStatus = Literal["draft", "frozen", "superseded"]
WorkflowRunStatus = Literal["pending", "running", "paused", "completed", "failed", "cancelled"]


class ProtocolUserMention(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    target_kind: Literal["user"] = Field(default="user", alias="targetKind")
    target_id: str = Field(alias="targetId")
    display_name: str = Field(default="", alias="displayName")


class WorkflowNode(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    kind: WorkflowNodeKind = "agent"
    agent_id: str | None = None
    title: str
    agent_name: str = "系统"
    description: str | None = None
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    timeout_seconds: int | None = None
    requires_human_review: bool = False
    mentions: list[ProtocolUserMention] = Field(default_factory=list)
    allowed_read_refs: list[str] = Field(default_factory=list, alias="allowedReadRefs")
    allowed_write_operations: list[str] = Field(
        default_factory=list,
        alias="allowedWriteOperations",
    )


class WorkflowEdge(BaseModel):
    from_node: str = Field(alias="from")
    to: str
    kind: WorkflowEdgeKind = "normal"
    condition: str | None = None

    model_config = {"populate_by_name": True}


class WorkflowSecurity(BaseModel):
    review_points: list[str] = Field(default_factory=list)
    required_agents: list[str] = Field(default_factory=list)
    max_rollback_count: int = 1


class WorkflowSpec(BaseModel):
    version: str = "1.0"
    event_id: str
    entry: str
    nodes: list[WorkflowNode]
    edges: list[WorkflowEdge] = Field(default_factory=list)
    security: WorkflowSecurity = Field(default_factory=WorkflowSecurity)
    metadata: dict[str, str] = Field(default_factory=dict)


class WorkflowSpecRecord(BaseModel):
    workflow_id: str
    version: int
    status: WorkflowSpecStatus = "draft"
    spec: WorkflowSpec
    parent_version: int | None = None


class NodeResultRecord(BaseModel):
    nodeId: str
    agentId: str | None = None
    status: str
    summary: str
    structuredData: dict[str, Any] = Field(default_factory=dict)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    handoff: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    rawText: str | None = None
    createdAt: str


class UserGuidanceRecord(BaseModel):
    message_id: str
    text: str
    node_id: str | None = None
    agent_id: str | None = None
    action_ids: list[str] = Field(default_factory=list)
    created_at: str
    consumed_at: str | None = None
    resolution_intent: str | None = None
    resolution_question_kind: str | None = None
    selected_choice_label: str | None = None
    answers: list[dict[str, Any]] | None = None


class WorkflowRunRecord(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    run_id: str
    workflow_id: str
    thread_id: str
    spec_version: int
    converter_pipeline: bool = Field(default=False, alias="converterPipeline")
    status: WorkflowRunStatus = "pending"
    current_node_id: str | None = None
    paused_node_id: str | None = None
    outputs: dict[str, dict[str, Any]] = Field(default_factory=dict)
    node_results: dict[str, NodeResultRecord] = Field(default_factory=dict)
    node_user_guidance: dict[str, list[UserGuidanceRecord]] = Field(default_factory=dict)
    queued_user_guidance: list[UserGuidanceRecord] = Field(default_factory=list)
    notified_node_mention_ids: list[str] = Field(default_factory=list)
    resume_count: int = 0
    started_at: str | None = None
    ended_at: str | None = None
    error: str | None = None


class AgentSessionRecord(BaseModel):
    agent_id: str
    session_id: str
    user_id: str
    channel: str
    created_at: str
    updated_at: str
    last_context_stable_digest: str | None = None
    last_context_node_id: str | None = None


class AuditLogRecord(BaseModel):
    action: str
    at: str
    actor: str = "system"
    payload: dict = Field(default_factory=dict)


def node_has_business_data_access(node: WorkflowNode) -> bool:
    """True when the node explicitly declares at least one read ref or write operation."""
    return bool(node.allowed_read_refs or node.allowed_write_operations)


AGENT_NAME_TO_ID: dict[str, tuple[str, str]] = {
    "AI 产品经理": ("agent_pm", "需求澄清与方案"),
    "AI 开发工程师": ("agent_dev", "实现与联调"),
    "AI 安全审查": ("agent_safety", "测试验收"),
    "张经理": ("manager", "任务理解与分析"),
}


def effective_workflow_edges(spec: WorkflowSpec) -> list[WorkflowEdge]:
    """Return explicit edges, or infer a linear chain when the spec omits edges."""
    if spec.edges:
        return list(spec.edges)
    nodes = spec.nodes
    if len(nodes) < 2:
        return []
    return [
        WorkflowEdge.model_validate({"from": nodes[i].id, "to": nodes[i + 1].id})
        for i in range(len(nodes) - 1)
    ]


def build_linear_spec(
    event_id: str,
    plan_steps: list[str],
    assignees: list[str],
    agent_ids: list[str] | None = None,
) -> WorkflowSpec:
    nodes: list[WorkflowNode] = []
    edges: list[WorkflowEdge] = []
    prev_id: str | None = None

    for i, assignee in enumerate(assignees):
        default_agent_id, default_title = AGENT_NAME_TO_ID.get(assignee, (f"agent_{i}", f"步骤 {i + 1}"))
        agent_id = agent_ids[i] if agent_ids and i < len(agent_ids) else default_agent_id
        title = plan_steps[i] if i < len(plan_steps) else default_title
        node_id = f"node_{i + 1}"
        nodes.append(
            WorkflowNode(
                id=node_id,
                kind="agent",
                agent_id=agent_id,
                title=title,
                agent_name=assignee,
                description=f"由 {assignee} 完成：{title}",
                inputs=["user_task"] if i == 0 else [f"node_{i}_output"],
                outputs=[f"{node_id}_output"],
            )
        )
        if prev_id:
            edges.append(WorkflowEdge(**{"from": prev_id, "to": node_id}))
        prev_id = node_id

    if not nodes:
        nodes.append(
            WorkflowNode(
                id="node_1",
                kind="agent",
                agent_id="agent_pm",
                title=plan_steps[0] if plan_steps else "执行任务",
                agent_name="AI 产品经理",
                description="默认执行任务节点",
                inputs=["user_task"],
                outputs=["node_1_output"],
            )
        )

    return WorkflowSpec(
        event_id=event_id,
        entry=nodes[0].id,
        nodes=nodes,
        edges=edges,
    )
