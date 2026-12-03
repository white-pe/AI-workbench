from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator

from linli_workbench.domain.risk_monitoring import RiskAssessmentRecord, RiskMonitorMode


class EventSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    title: str
    lifecycle: str
    status: Literal["in_progress", "completed"]
    statusLabel: str | None = None
    createdAt: str
    updatedAt: str | None = None
    acceptance_eligible: bool = Field(default=False, alias="acceptanceEligible")
    created_by_user_id: int | None = Field(default=None, alias="createdByUserId")
    has_pending_human_action: bool = Field(default=False, alias="hasPendingHumanAction")
    folder_id: str | None = Field(default=None, alias="folderId")
    data_source_id: str | None = Field(default=None, alias="dataSourceId")
    risk_monitor_mode: RiskMonitorMode = Field(default="strict", alias="riskMonitorMode")
    auto_proceed_enabled: bool = Field(default=False, alias="autoProceedEnabled")


WorkflowRunStatus = Literal["pending", "running", "paused", "completed", "failed", "cancelled"]


class WorkflowRunView(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    run_id: str = Field(alias="runId")
    status: WorkflowRunStatus
    error: str | None = None
    ended_at: str | None = Field(default=None, alias="endedAt")
    converter_pipeline: bool = Field(default=False, alias="converterPipeline")


MentionBlockReason = Literal["executing", "not_started", "self"]


class Member(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    role: str
    tag: str
    online: bool | None = None
    mentionable: bool = True
    mention_block_reason: MentionBlockReason | None = Field(default=None, alias="mentionBlockReason")


class WorkflowStep(BaseModel):
    id: str
    time: str
    title: str
    desc: str
    role: str
    state: Literal["done", "active", "pending", "skipped"]
    nodeId: str | None = None
    agentId: str | None = None
    statusLabel: str | None = None
    startedAt: str | None = None
    completedAt: str | None = None
    latestOutput: str | None = None
    messageId: str | None = None


class WorkflowEdgeView(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_node_id: str = Field(alias="fromNodeId")
    to_node_id: str = Field(alias="toNodeId")
    kind: Literal["normal", "condition", "rollback"] = "normal"
    condition: str | None = None
    label: str | None = None


class FileItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    who: str
    when: str
    size: str
    ext: Literal["doc", "pdf", "ppt", "xls", "txt"]
    mimeType: str | None = None
    byteSize: int | None = None
    objectKey: str | None = None
    artifactRef: str | None = None
    source: Literal["upload", "artifact", "generated"] = "upload"
    description: str | None = None
    signedDownloadUrl: str | None = None
    signedUrlExpiresAt: str | None = None
    accessUrl: str | None = None
    hiddenFromFileList: bool | None = None
    ossSyncState: Literal["pending", "ready", "failed"] | None = None


class ScreenshotAccessEntry(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    path: str
    fileId: str
    accessUrl: str
    ossSyncState: Literal["pending", "ready", "failed"] | None = None
    signedDownloadUrl: str | None = None


class AgentQuestionChoiceView(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    label: str
    resolutionIntent: Literal["confirm", "supplement", "select"] = Field(
        default="select",
        validation_alias=AliasChoices("resolutionIntent", "resolution_intent"),
    )


class AgentQuestionView(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    field: str | None = None
    reason: str
    questionKind: Literal["flow_gate", "business", "open"] = Field(
        default="business",
        validation_alias=AliasChoices("questionKind", "question_kind"),
    )
    options: list[str] = Field(default_factory=list)
    choices: list[AgentQuestionChoiceView] = Field(default_factory=list)
    required: bool = True


class AgentHandoffView(BaseModel):
    nextSuggestedNode: str | None = None
    requestedStateAction: str | None = None
    routing: Literal["pass", "revise", "escalate"] | None = None
    notes: str = ""


class PendingHumanAction(BaseModel):
    id: str | None = None
    nodeId: str | None = None
    agentId: str | None = None
    status: str | None = None
    summary: str = ""
    questions: list[AgentQuestionView] = Field(default_factory=list)
    handoff: AgentHandoffView | dict[str, Any] = Field(default_factory=AgentHandoffView)
    actionType: str = "confirm"
    availableActions: list[str] = Field(default_factory=list)
    source: str = "agent_result"
    resolved: bool = False
    resolutionText: str | None = None
    resolutionFiles: list[str] = Field(default_factory=list)
    resolvedAt: str | None = None
    createdAt: str | None = None
    riskAssessmentId: str | None = None
    riskStage: str | None = None


class TextFilePreview(BaseModel):
    name: str
    mimeType: str
    content: str


class MessageBase(BaseModel):
    id: str
    at: str
    author: str
    authorRole: str | None = None


class StreamPart(BaseModel):
    id: str
    type: Literal["text", "thought", "tool_call", "tool_result", "status", "error"]
    title: str | None = None
    content: str | None = None
    toolName: str | None = None
    toolCallId: str | None = None
    toolInput: Any | None = None
    toolOutput: Any | None = None
    status: Literal["running", "done", "error"] | None = None
    sequence: int
    at: str


class MessagePlanning(MessageBase):
    """Legacy persisted row; new events use MessageAgent + protocolPayload manager_plan."""

    kind: Literal["planning"] = "planning"
    description: str
    planSteps: list[str]
    assignees: list[str]
    riskReview: str


class MessageMention(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    target_kind: Literal["manager", "agent", "user"] = Field(alias="targetKind")
    target_id: str = Field(alias="targetId")
    display_name: str = Field(alias="displayName")
    span_start: int | None = Field(default=None, alias="spanStart")
    span_end: int | None = Field(default=None, alias="spanEnd")


class MessageAgent(MessageBase):
    kind: Literal["agent"] = "agent"
    summary: str
    statusLabel: str
    status: Literal["running", "done", "pending"]
    actorType: Literal["manager", "agent"] = "agent"
    nodeId: str | None = None
    agentId: str | None = None
    streamParts: list[StreamPart] = Field(default_factory=list)
    displayText: str | None = None
    protocolPayload: dict[str, Any] | None = None
    protocolParseStatus: Literal["parsed", "missing", "invalid"] | None = None
    executionPhase: Literal["worker", "converter"] | None = None
    linkedMessageId: str | None = None
    mentions: list[MessageMention] = Field(default_factory=list)


class MessageSummary(MessageBase):
    kind: Literal["summary"] = "summary"
    title: str
    body: str
    deadline: str | None = None
    mentionAll: bool | None = None
    requiresAcceptance: bool | None = None


class MessageUserText(MessageBase):
    kind: Literal["user_text"] = "user_text"
    text: str
    mentions: list[MessageMention] = Field(default_factory=list)
    file_ids: list[str] = Field(default_factory=list, alias="fileIds")


Message = MessagePlanning | MessageAgent | MessageSummary | MessageUserText


class EventDetailCore(EventSummary):
    """Lightweight event detail: summary fields plus members and execution metadata."""

    members: list[Member]
    pendingHumanActions: list[PendingHumanAction] = Field(default_factory=list)
    planning_message_id: str | None = Field(default=None, alias="planningMessageId")
    last_workflow_run: WorkflowRunView | None = Field(default=None, alias="lastWorkflowRun")
    planning_error: str | None = Field(default=None, alias="planningError")


class EventWorkflowFragment(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    workflow: list[WorkflowStep]
    workflow_edges: list[WorkflowEdgeView] = Field(default_factory=list, alias="workflowEdges")


class EventDetail(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    members: list[Member]
    workflow: list[WorkflowStep]
    workflow_edges: list[WorkflowEdgeView] = Field(default_factory=list, alias="workflowEdges")
    files: list[FileItem]
    messages: list[Message]
    pendingHumanActions: list[PendingHumanAction] = Field(default_factory=list)
    riskAssessments: list[RiskAssessmentRecord] = Field(default_factory=list)
    staged_files: list[FileItem] = Field(default_factory=list, alias="stagedFiles")
    planning_message_id: str | None = Field(default=None, alias="planningMessageId")
    last_workflow_run: WorkflowRunView | None = Field(default=None, alias="lastWorkflowRun")
    planning_error: str | None = Field(default=None, alias="planningError")


class StagedFilesCommit(BaseModel):
    model_config = {"populate_by_name": True}

    file_ids: list[str] = Field(min_length=1, alias="fileIds")


class UserMessageCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    text: str = ""
    mentions: list[MessageMention] = Field(default_factory=list)
    file_ids: list[str] = Field(default_factory=list, alias="fileIds")

    @model_validator(mode="after")
    def require_text_or_files(self) -> "UserMessageCreate":
        if not self.text.strip() and not self.file_ids:
            raise ValueError("text 与 fileIds 至少提供一项")
        return self


class UserMessageDelivery(BaseModel):
    mode: Literal[
        "planning",
        "planning_revision",
        "agent_guidance",
        "queued",
        "plain",
        "direct_agent",
    ]
    status: Literal["scheduled", "delivered", "queued", "saved"]
    targetNodeId: str | None = None
    targetAgentId: str | None = None
    targetAgentName: str | None = None
    target_kind: Literal["manager", "agent"] | None = Field(default=None, alias="targetKind")
    ignored_mentions: list[MessageMention] = Field(default_factory=list, alias="ignoredMentions")
    message: str | None = None


class UserMessageResponse(BaseModel):
    message: MessageUserText
    delivery: UserMessageDelivery


class HumanActionAnswerItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    question_index: int = Field(alias="questionIndex")
    field: str | None = None
    choice_index: int | None = Field(default=None, alias="choiceIndex")
    label: str | None = None
    text: str | None = None


class HumanActionResolveRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    resolution_intent: Literal["confirm", "supplement", "select", "answer_form"] = Field(
        alias="resolutionIntent"
    )
    question_index: int | None = Field(default=None, alias="questionIndex")
    choice_index: int | None = Field(default=None, alias="choiceIndex")
    label: str | None = None
    detail_text: str | None = Field(default=None, alias="detailText", max_length=2000)
    file_ids: list[str] = Field(default_factory=list, alias="fileIds")
    answers: list[HumanActionAnswerItem] = Field(default_factory=list)


class HumanActionResolveResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_message_id: str = Field(alias="userMessageId")
    delivery: UserMessageDelivery


class EventCreate(BaseModel):
    model_config = {"populate_by_name": True}

    title: str | None = None
    manager_id: str | None = Field(default=None, alias="managerId")
    agent_ids: list[str] = Field(default_factory=list, alias="agentIds")
    guide_draft: bool = Field(default=False, alias="guideDraft")
    data_source_id: str | None = Field(default=None, alias="dataSourceId")
    risk_monitor_mode: RiskMonitorMode = Field(default="strict", alias="riskMonitorMode")
    auto_proceed_enabled: bool = Field(default=False, alias="autoProceedEnabled")


class EventPatch(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    title: str | None = Field(default=None, min_length=1, max_length=80)
    data_source_id: str | None = Field(default=None, alias="dataSourceId")


class EventGuideSubmit(BaseModel):
    model_config = {"populate_by_name": True}

    title: str | None = None
    manager_id: str = Field(alias="managerId")
    agent_ids: list[str] = Field(min_length=1, alias="agentIds")
    text: str = Field(min_length=1)
    data_source_id: str | None = Field(default=None, alias="dataSourceId")
    participant_user_ids: list[int] = Field(default_factory=list, alias="participantUserIds")
    risk_monitor_mode: RiskMonitorMode = Field(default="strict", alias="riskMonitorMode")
    auto_proceed_enabled: bool = Field(default=False, alias="autoProceedEnabled")


class EventGuideSubmitResponse(BaseModel):
    summary: EventSummary
    message: MessageUserText
    delivery: UserMessageDelivery


class CancelExecutionResponse(BaseModel):
    status: Literal["cancelled"]
    message: str
    runId: str | None = None


class NodeBusinessWriteRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    event_id: str = Field(alias="eventId")
    node_id: str = Field(alias="nodeId")
    operation: str
    data_source_id: str = Field(alias="dataSourceId")
    idempotency_key: str = Field(alias="idempotencyKey")
    payload: dict[str, Any] = Field(default_factory=dict)


class NodeBusinessWriteResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    result_refs: dict[str, Any] = Field(alias="resultRefs")
    merged_structured: dict[str, Any] = Field(default_factory=dict, alias="mergedStructured")


class NodeBusinessReadRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    event_id: str = Field(alias="eventId")
    node_id: str = Field(alias="nodeId")
    data_source_id: str = Field(alias="dataSourceId")
    ref: str
    limit: int = 20
    offset: int = 0


class NodeBusinessReadResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    data: dict[str, Any]
