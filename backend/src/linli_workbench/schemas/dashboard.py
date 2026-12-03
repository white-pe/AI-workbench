from typing import Literal

from pydantic import BaseModel, Field


AgentCatalogStatus = Literal["online", "offline"]
AgentRunStatus = Literal["running", "online", "offline"]
RiskLevel = Literal["high", "medium", "low"]


class DashboardWorkerRow(BaseModel):
    id: str
    name: str
    role: str
    status: AgentRunStatus
    statusLabel: str
    currentTask: str
    progress: int | None = None
    responseTime: str
    durationSeconds: int | None = None


class DashboardWorkerSection(BaseModel):
    total: int
    rows: list[DashboardWorkerRow]


class DashboardRiskItem(BaseModel):
    id: str
    title: str
    subtitle: str
    level: RiskLevel
    levelLabel: str
    time: str


class DashboardRiskSection(BaseModel):
    total: int
    items: list[DashboardRiskItem]


class DashboardResponseTimeBucket(BaseModel):
    maxSeconds: int | None
    count: int


class DashboardResponseTimeSection(BaseModel):
    buckets: list[DashboardResponseTimeBucket]
    filters: list[str]


class DashboardSnapshot(BaseModel):
    workers: DashboardWorkerSection
    risks: DashboardRiskSection
    responseTime: DashboardResponseTimeSection
    generatedAt: str


# Overview stats normalize raw draft into establishing at aggregation time.
OverviewDisplayLifecycle = Literal[
    "establishing",
    "awaiting_confirmation",
    "executing",
    "awaiting_acceptance",
    "completed",
]


class DashboardOverviewTotals(BaseModel):
    total: int
    inProgress: int
    completedTotal: int
    awaitingAcceptance: int
    executing: int
    awaitingConfirmation: int
    sessionUnplannedCount: int
    hasPendingHumanAction: int
    cancelRequested: int
    hasParticipantsCount: int
    boundDataSourceCount: int


class DashboardOverviewLifecycleItem(BaseModel):
    lifecycle: OverviewDisplayLifecycle
    count: int


class DashboardOverviewWindowSummary(BaseModel):
    created: int
    completed: int


class DashboardOverviewTrendPoint(BaseModel):
    date: str
    dailyCreated: int
    dailyCompleted: int


class DashboardOverviewTrends(BaseModel):
    recent7Days: list[DashboardOverviewTrendPoint]
    recent30Days: list[DashboardOverviewTrendPoint]


class DashboardOverviewDurationStats(BaseModel):
    averageSeconds: int | None = None
    medianSeconds: int | None = None


class DashboardOverviewFunnelStep(BaseModel):
    stage: OverviewDisplayLifecycle
    count: int


class DashboardOverviewBreakdownItem(BaseModel):
    id: str
    label: str
    count: int


class DashboardOverviewFolderStats(BaseModel):
    folderedCount: int
    totalCount: int
    rate: float = Field(description="0-1 ratio of events placed in a user folder")


class DashboardOverviewSnapshot(BaseModel):
    totals: DashboardOverviewTotals
    lifecycleBreakdown: list[DashboardOverviewLifecycleItem]
    timeWindow: dict[str, DashboardOverviewWindowSummary]
    trends: DashboardOverviewTrends
    duration: DashboardOverviewDurationStats
    funnel: list[DashboardOverviewFunnelStep]
    topCreators: list[DashboardOverviewBreakdownItem]
    dataSourceBreakdown: list[DashboardOverviewBreakdownItem]
    managerBreakdown: list[DashboardOverviewBreakdownItem]
    folderOrganization: DashboardOverviewFolderStats
    generatedAt: str


class DashboardWorkflowRunStatusItem(BaseModel):
    status: str
    count: int


class DashboardWorkflowRunWindowSummary(BaseModel):
    totalRuns: int
    completedRuns: int
    failedRuns: int


class DashboardWorkflowDurationPercentiles(BaseModel):
    p50Seconds: int | None = None
    p90Seconds: int | None = None
    p99Seconds: int | None = None


class DashboardWorkflowRunStats(BaseModel):
    total: int
    statusBreakdown: list[DashboardWorkflowRunStatusItem]
    successRate: float | None = None
    failureRate: float | None = None
    pausedRate: float | None = None
    cancelledRate: float | None = None
    duration: DashboardOverviewDurationStats
    durationPercentiles: DashboardWorkflowDurationPercentiles
    averageResumeCount: float | None = None
    highResumeEventCount: int
    timeWindow: dict[str, DashboardWorkflowRunWindowSummary]


class DashboardWorkflowAuditCounts(BaseModel):
    draftCreated: int
    draftFailed: int
    planningBlockedByRisk: int
    workflowCompleted: int
    workflowFailed: int
    workflowPaused: int
    executionCancelled: int


class DashboardWorkflowTimeWindowAuditCounts(BaseModel):
    draftCreated: int
    draftFailed: int
    planningBlockedByRisk: int
    workflowCompleted: int
    workflowFailed: int
    workflowPaused: int
    executionCancelled: int
    routingDeprecatedFallback: int
    protocolParseFailed: int


class DashboardWorkflowPlanningStats(BaseModel):
    specVersionCountTotal: int
    audit: DashboardWorkflowAuditCounts
    timeWindow: dict[str, DashboardWorkflowTimeWindowAuditCounts]


class DashboardWorkflowNodeStateCounts(BaseModel):
    total: int
    done: int
    active: int
    pending: int
    skipped: int


class DashboardWorkflowNodeStats(BaseModel):
    stateCounts: DashboardWorkflowNodeStateCounts
    completionRate: float | None = None
    skipRate: float | None = None
    averageStepDurationSeconds: int | None = None
    slowestNodes: list[DashboardOverviewBreakdownItem]
    topNodeFailures: list[DashboardOverviewBreakdownItem]


class DashboardWorkflowEdgeKindRates(BaseModel):
    conditionRate: float | None = None
    rollbackRate: float | None = None
    normalRate: float | None = None
    totalEdges: int


class DashboardWorkflowAcceptanceStats(BaseModel):
    firstRunSuccessRate: float | None = None
    acceptanceConversionRate: float | None = None
    acceptanceWaitDuration: DashboardOverviewDurationStats


class DashboardProtocolParseBreakdown(BaseModel):
    planningRisk: int = 0
    converter: int = 0
    converterTimeout: int = 0
    converterManagerMissing: int = 0
    converterContextTruncated: int = 0


class DashboardWorkflowQualityStats(BaseModel):
    edgeKindRates: DashboardWorkflowEdgeKindRates
    routingDeprecatedFallbackCount: int
    protocolParseFailedCount: int
    protocol_parse_breakdown: DashboardProtocolParseBreakdown = Field(
        default_factory=DashboardProtocolParseBreakdown,
        alias="protocolParseBreakdown",
    )
    acceptance: DashboardWorkflowAcceptanceStats


class DashboardWorkflowExecutionSnapshot(BaseModel):
    runStats: DashboardWorkflowRunStats
    planningAndLifecycle: DashboardWorkflowPlanningStats
    nodeStats: DashboardWorkflowNodeStats
    edgesAndQuality: DashboardWorkflowQualityStats
    generatedAt: str


class DashboardDigitalWorkersCatalogStatus(BaseModel):
    online: int
    offline: int


class DashboardDigitalWorkersRuntimeStatus(BaseModel):
    running: int
    activeStepCount: int


class DashboardDigitalWorkersCatalogStats(BaseModel):
    totalAgents: int
    catalogStatus: DashboardDigitalWorkersCatalogStatus
    runtimeStatus: DashboardDigitalWorkersRuntimeStatus


class DashboardDigitalWorkersAgentRow(BaseModel):
    id: str
    label: str
    role: str
    catalogStatus: AgentCatalogStatus
    displayStatus: AgentRunStatus
    eventsParticipated: int
    stepExecutions: int
    stepSuccessRate: float | None = None
    pendingStepCount: int
    averageDurationSeconds: int | None = None
    responseTimeBuckets: list[DashboardResponseTimeBucket]
    pendingHumanActions: int
    agentMessages: int
    streamAnomalyMessages: int


class DashboardDigitalWorkersMemberRoleStats(BaseModel):
    managers: int
    workers: int


class DashboardDigitalWorkersStreamAnomalyStats(BaseModel):
    invalidOrMissingMessages: int
    protocolParseFailedAudits: int
    converterStageParseFailed: int = 0
    unresolvedProtocolPending: int
    streamAnomalyTotal: int


class DashboardDigitalWorkersRiskCoverage(BaseModel):
    withMonitor: int
    total: int
    rate: float


class DashboardDigitalWorkersOfflineAlert(BaseModel):
    agentId: str
    label: str
    activeStepCount: int


class DashboardDigitalWorkersRoleDuration(BaseModel):
    role: str
    count: int
    averageSeconds: int | None = None
    medianSeconds: int | None = None


class DashboardDigitalWorkersResponseTimeSection(BaseModel):
    buckets: list[DashboardResponseTimeBucket]
    byAgent: dict[str, list[DashboardResponseTimeBucket]]


class DashboardDigitalWorkersExecutionSummary(BaseModel):
    label: str
    stepSuccessRate: float | None = None
    averageDurationSeconds: int | None = None
    pendingStepCount: int


class DashboardDigitalWorkersSnapshot(BaseModel):
    catalog: DashboardDigitalWorkersCatalogStats
    agents: list[DashboardDigitalWorkersAgentRow]
    busiestAgents: list[DashboardOverviewBreakdownItem]
    lowActivityAgents: list[DashboardOverviewBreakdownItem]
    lowActivityRecentDays: int
    memberRoles: DashboardDigitalWorkersMemberRoleStats
    riskCoverage: DashboardDigitalWorkersRiskCoverage
    streamAnomalies: DashboardDigitalWorkersStreamAnomalyStats
    durationByRole: list[DashboardDigitalWorkersRoleDuration]
    offlineAlerts: list[DashboardDigitalWorkersOfflineAlert]
    responseTime: DashboardDigitalWorkersResponseTimeSection
    executionSummary: DashboardDigitalWorkersExecutionSummary
    generatedAt: str


class DashboardHumanInLoopPendingTotals(BaseModel):
    unresolved: int
    resolved: int
    resolutionRate: float | None = None
    overdueUnresolved: int
    withResolutionFiles: int
    averagePerEvent: float | None = None


class DashboardHumanInLoopPendingBreakdownSlice(BaseModel):
    byStatus: list[DashboardOverviewBreakdownItem]
    byActionType: list[DashboardOverviewBreakdownItem]
    bySource: list[DashboardOverviewBreakdownItem]


class DashboardHumanInLoopPendingBreakdown(BaseModel):
    unresolved: DashboardHumanInLoopPendingBreakdownSlice
    all: DashboardHumanInLoopPendingBreakdownSlice


class DashboardHumanInLoopResolutionDuration(BaseModel):
    averageSeconds: int | None = None
    p90Seconds: int | None = None


class DashboardHumanInLoopBacklogTrendPoint(BaseModel):
    date: str
    createdCount: int
    openEndOfDay: int


class DashboardHumanInLoopBacklogTrend(BaseModel):
    recent7Days: list[DashboardHumanInLoopBacklogTrendPoint]
    recent30Days: list[DashboardHumanInLoopBacklogTrendPoint]


class DashboardHumanInLoopGuidanceTotals(BaseModel):
    queued: int
    delivered: int
    resumedWithGuidance: int


class DashboardHumanInLoopGuidanceWindowCounts(BaseModel):
    queued: int
    delivered: int
    resumedWithGuidance: int


class DashboardHumanInLoopGuidanceStats(BaseModel):
    totals: DashboardHumanInLoopGuidanceTotals
    timeWindow: dict[str, DashboardHumanInLoopGuidanceWindowCounts]


class DashboardHumanInLoopHumanConfirmationTotals(BaseModel):
    emailsSent: int
    emailsSkipped: int
    emailsFailed: int


class DashboardHumanInLoopHumanConfirmationWindowCounts(BaseModel):
    emailsSent: int
    emailsSkipped: int
    emailsFailed: int


class DashboardHumanInLoopHumanConfirmationStats(BaseModel):
    totals: DashboardHumanInLoopHumanConfirmationTotals
    timeWindow: dict[str, DashboardHumanInLoopHumanConfirmationWindowCounts]


class DashboardHumanInLoopCollaborationStats(BaseModel):
    distinctCollaboratorUsers: int
    averageCollaboratorsPerEvent: float | None = None
    userMentionMessageCount: int


class DashboardHumanInLoopSnapshot(BaseModel):
    scopeEventCount: int
    overdueHours: int
    pendingTotals: DashboardHumanInLoopPendingTotals
    pendingBreakdown: DashboardHumanInLoopPendingBreakdown
    resolutionDuration: DashboardHumanInLoopResolutionDuration
    pendingBacklogTrend: DashboardHumanInLoopBacklogTrend
    userGuidance: DashboardHumanInLoopGuidanceStats
    humanConfirmation: DashboardHumanInLoopHumanConfirmationStats
    collaboration: DashboardHumanInLoopCollaborationStats
    generatedAt: str


class DashboardRiskComplianceAssessmentTotals(BaseModel):
    total: int
    shouldBlockCount: int
    blockRate: float | None = None
    highRiskEventCount: int
    findingsTotal: int
    avgFindingsPerAssessment: float | None = None
    attentionCount: int
    requiredHumanActionsCount: int
    finalReviewPassRate: float | None = None
    finalReviewTotal: int


class DashboardRiskComplianceTrendPoint(BaseModel):
    date: str
    assessmentCount: int
    highCriticalCount: int


class DashboardRiskComplianceTrend(BaseModel):
    recent7Days: list[DashboardRiskComplianceTrendPoint]
    recent30Days: list[DashboardRiskComplianceTrendPoint]


class DashboardRiskComplianceLifecycleCrossTabRow(BaseModel):
    level: str
    levelLabel: str
    countsByLifecycle: dict[str, int]


class DashboardRiskComplianceLifecycleCrossTab(BaseModel):
    lifecycleColumns: list[DashboardOverviewBreakdownItem]
    rows: list[DashboardRiskComplianceLifecycleCrossTabRow]


class DashboardRiskComplianceFlowInterruption(BaseModel):
    unresolvedRiskPending: int
    historicalRiskPending: int
    planningBlockedByRiskAudit: int


class DashboardRiskComplianceAuditCounts(BaseModel):
    riskProtocolParseFailed: int
    planningBlockedByRisk: int


class DashboardRiskComplianceRepeatEventItem(BaseModel):
    eventId: str
    title: str
    count: int


class DashboardRiskComplianceRepeatAssessment(BaseModel):
    eventsWithMultiple: int
    topEvents: list[DashboardRiskComplianceRepeatEventItem]


class DashboardRiskComplianceSnapshot(BaseModel):
    scopeEventCount: int
    assessmentTotals: DashboardRiskComplianceAssessmentTotals
    levelBreakdown: list[DashboardOverviewBreakdownItem]
    stageBreakdown: list[DashboardOverviewBreakdownItem]
    riskTrend: DashboardRiskComplianceTrend
    lifecycleCrossTab: DashboardRiskComplianceLifecycleCrossTab
    flowInterruption: DashboardRiskComplianceFlowInterruption
    auditCounts: DashboardRiskComplianceAuditCounts
    monitorAgentBreakdown: list[DashboardOverviewBreakdownItem]
    repeatAssessment: DashboardRiskComplianceRepeatAssessment
    generatedAt: str


class DashboardCollaborationFilesMessageTotals(BaseModel):
    totalCount: int
    userTextCount: int
    agentCount: int
    planningCount: int


class DashboardCollaborationFilesMessageTrendPoint(BaseModel):
    date: str
    messageCount: int


class DashboardCollaborationFilesMessageTrend(BaseModel):
    recent7Days: list[DashboardCollaborationFilesMessageTrendPoint]
    recent30Days: list[DashboardCollaborationFilesMessageTrendPoint]


class DashboardCollaborationFilesMessageActivity(BaseModel):
    averageMessagesPerEvent: float
    activeConversationEventCount: int


class DashboardCollaborationFilesFileTotals(BaseModel):
    fileCount: int
    stagedFileCount: int
    totalBytes: int
    averageFilesPerEvent: float
    largeFileCount: int
    largeFileThresholdBytes: int


class DashboardCollaborationFilesNotificationStats(BaseModel):
    totalCount: int
    unreadCount: int
    readRate: float


class DashboardCollaborationFilesCollaborationAudit(BaseModel):
    eventRenameCount: int
    managerClarificationCount: int


class DashboardCollaborationFilesSnapshot(BaseModel):
    scopeEventCount: int
    messageTotals: DashboardCollaborationFilesMessageTotals
    messageKindBreakdown: list[DashboardOverviewBreakdownItem]
    messageTrend: DashboardCollaborationFilesMessageTrend
    messageActivity: DashboardCollaborationFilesMessageActivity
    fileTotals: DashboardCollaborationFilesFileTotals
    fileExtBreakdown: list[DashboardOverviewBreakdownItem]
    fileSourceBreakdown: list[DashboardOverviewBreakdownItem]
    notificationStats: DashboardCollaborationFilesNotificationStats
    notificationKindBreakdown: list[DashboardOverviewBreakdownItem]
    notificationEmailStatusBreakdown: list[DashboardOverviewBreakdownItem]
    collaborationAudit: DashboardCollaborationFilesCollaborationAudit
    generatedAt: str
