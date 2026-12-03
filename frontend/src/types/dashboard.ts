export type DeAgentCatalogStatus = 'online' | 'offline';
export type DeAgentRunStatus = 'running' | 'online' | 'offline';

export type DeRiskLevel = 'high' | 'medium' | 'low';

export interface DeDigitalWorkerRow {
  id: string;
  name: string;
  role: string;
  status: DeAgentRunStatus;
  statusLabel: string;
  currentTask: string;
  progress: number | null;
  responseTime: string;
  durationSeconds?: number | null;
}

export interface DeRiskItem {
  id: string;
  title: string;
  subtitle: string;
  level: DeRiskLevel;
  levelLabel: string;
  time: string;
}

export interface DeResponseTimeBucket {
  maxSeconds: number | null;
  count: number;
}

export interface DeDashboardWorkerSection {
  total: number;
  rows: DeDigitalWorkerRow[];
}

export interface DeDashboardRiskSection {
  total: number;
  items: DeRiskItem[];
}

export interface DeDashboardResponseTimeSection {
  buckets: DeResponseTimeBucket[];
  filters: string[];
}

export interface DeDashboardSnapshot {
  workers: DeDashboardWorkerSection;
  risks: DeDashboardRiskSection;
  responseTime: DeDashboardResponseTimeSection;
  generatedAt: string;
}

/** 展示层 lifecycle（统计时 draft 已归入 establishing / 规划中） */
export type DeOverviewDisplayLifecycle =
  | 'establishing'
  | 'awaiting_confirmation'
  | 'executing'
  | 'awaiting_acceptance'
  | 'completed';

/** @deprecated 仅兼容旧引用；overview 使用 DeOverviewDisplayLifecycle */
export type DeEventLifecycle = DeOverviewDisplayLifecycle | 'draft';

export interface DeDashboardOverviewTotals {
  total: number;
  inProgress: number;
  completedTotal: number;
  awaitingAcceptance: number;
  executing: number;
  awaitingConfirmation: number;
  sessionUnplannedCount: number;
  hasPendingHumanAction: number;
  cancelRequested: number;
  hasParticipantsCount: number;
  boundDataSourceCount: number;
}

export interface DeDashboardOverviewLifecycleItem {
  lifecycle: DeOverviewDisplayLifecycle;
  count: number;
}

export interface DeDashboardOverviewWindowSummary {
  created: number;
  completed: number;
}

export type DeDashboardOverviewTimeWindowKey =
  | 'today'
  | 'thisWeek'
  | 'thisMonth'
  | 'recent7Days'
  | 'recent30Days';

export interface DeDashboardOverviewTrendPoint {
  date: string;
  dailyCreated: number;
  dailyCompleted: number;
}

export interface DeDashboardOverviewTrends {
  recent7Days: DeDashboardOverviewTrendPoint[];
  recent30Days: DeDashboardOverviewTrendPoint[];
}

export interface DeDashboardOverviewDurationStats {
  averageSeconds: number | null;
  medianSeconds: number | null;
}

export interface DeDashboardOverviewFunnelStep {
  stage: DeOverviewDisplayLifecycle;
  count: number;
}

export interface DeDashboardOverviewBreakdownItem {
  id: string;
  label: string;
  count: number;
}

export interface DeDashboardOverviewFolderStats {
  folderedCount: number;
  totalCount: number;
  rate: number;
}

export interface DeDashboardOverviewSnapshot {
  totals: DeDashboardOverviewTotals;
  lifecycleBreakdown: DeDashboardOverviewLifecycleItem[];
  timeWindow: Record<DeDashboardOverviewTimeWindowKey, DeDashboardOverviewWindowSummary>;
  trends: DeDashboardOverviewTrends;
  duration: DeDashboardOverviewDurationStats;
  funnel: DeDashboardOverviewFunnelStep[];
  topCreators: DeDashboardOverviewBreakdownItem[];
  dataSourceBreakdown: DeDashboardOverviewBreakdownItem[];
  managerBreakdown: DeDashboardOverviewBreakdownItem[];
  folderOrganization: DeDashboardOverviewFolderStats;
  generatedAt: string;
}

export type DeWorkflowRunStatus =
  | 'pending'
  | 'running'
  | 'paused'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface DeDashboardWorkflowRunStatusItem {
  status: DeWorkflowRunStatus | string;
  count: number;
}

export interface DeDashboardWorkflowRunWindowSummary {
  totalRuns: number;
  completedRuns: number;
  failedRuns: number;
}

export interface DeDashboardWorkflowDurationPercentiles {
  p50Seconds: number | null;
  p90Seconds: number | null;
  p99Seconds: number | null;
}

export interface DeDashboardWorkflowRunStats {
  total: number;
  statusBreakdown: DeDashboardWorkflowRunStatusItem[];
  successRate: number | null;
  failureRate: number | null;
  pausedRate: number | null;
  cancelledRate: number | null;
  duration: DeDashboardOverviewDurationStats;
  durationPercentiles: DeDashboardWorkflowDurationPercentiles;
  averageResumeCount: number | null;
  highResumeEventCount: number;
  timeWindow: Record<DeDashboardOverviewTimeWindowKey, DeDashboardWorkflowRunWindowSummary>;
}

export interface DeDashboardWorkflowAuditCounts {
  draftCreated: number;
  draftFailed: number;
  planningBlockedByRisk: number;
  workflowCompleted: number;
  workflowFailed: number;
  workflowPaused: number;
  executionCancelled: number;
}

export interface DeDashboardWorkflowTimeWindowAuditCounts {
  draftCreated: number;
  draftFailed: number;
  planningBlockedByRisk: number;
  workflowCompleted: number;
  workflowFailed: number;
  workflowPaused: number;
  executionCancelled: number;
  routingDeprecatedFallback: number;
  protocolParseFailed: number;
}

export interface DeDashboardWorkflowPlanningStats {
  specVersionCountTotal: number;
  audit: DeDashboardWorkflowAuditCounts;
  timeWindow: Record<DeDashboardOverviewTimeWindowKey, DeDashboardWorkflowTimeWindowAuditCounts>;
}

export interface DeDashboardWorkflowNodeStateCounts {
  total: number;
  done: number;
  active: number;
  pending: number;
  skipped: number;
}

export interface DeDashboardWorkflowNodeStats {
  stateCounts: DeDashboardWorkflowNodeStateCounts;
  completionRate: number | null;
  skipRate: number | null;
  averageStepDurationSeconds: number | null;
  slowestNodes: DeDashboardOverviewBreakdownItem[];
  topNodeFailures: DeDashboardOverviewBreakdownItem[];
}

export interface DeDashboardWorkflowEdgeKindRates {
  conditionRate: number | null;
  rollbackRate: number | null;
  normalRate: number | null;
  totalEdges: number;
}

export interface DeDashboardWorkflowAcceptanceStats {
  firstRunSuccessRate: number | null;
  acceptanceConversionRate: number | null;
  acceptanceWaitDuration: DeDashboardOverviewDurationStats;
}

export interface DeDashboardProtocolParseBreakdown {
  planningRisk: number;
  converter: number;
  converterTimeout: number;
  converterManagerMissing: number;
  converterContextTruncated: number;
}

export interface DeDashboardWorkflowQualityStats {
  edgeKindRates: DeDashboardWorkflowEdgeKindRates;
  routingDeprecatedFallbackCount: number;
  protocolParseFailedCount: number;
  protocolParseBreakdown?: DeDashboardProtocolParseBreakdown;
  acceptance: DeDashboardWorkflowAcceptanceStats;
}

export interface DeDashboardWorkflowExecutionSnapshot {
  runStats: DeDashboardWorkflowRunStats;
  planningAndLifecycle: DeDashboardWorkflowPlanningStats;
  nodeStats: DeDashboardWorkflowNodeStats;
  edgesAndQuality: DeDashboardWorkflowQualityStats;
  generatedAt: string;
}

export interface DeDashboardDigitalWorkersCatalogStatus {
  online: number;
  offline: number;
}

export interface DeDashboardDigitalWorkersRuntimeStatus {
  running: number;
  activeStepCount: number;
}

export interface DeDashboardDigitalWorkersCatalogStats {
  totalAgents: number;
  catalogStatus: DeDashboardDigitalWorkersCatalogStatus;
  runtimeStatus: DeDashboardDigitalWorkersRuntimeStatus;
}

export interface DeDashboardDigitalWorkersAgentRow {
  id: string;
  label: string;
  role: string;
  catalogStatus: DeAgentCatalogStatus;
  displayStatus: DeAgentRunStatus;
  eventsParticipated: number;
  stepExecutions: number;
  stepSuccessRate: number | null;
  pendingStepCount: number;
  averageDurationSeconds: number | null;
  responseTimeBuckets: DeResponseTimeBucket[];
  pendingHumanActions: number;
  agentMessages: number;
  streamAnomalyMessages: number;
}

export interface DeDashboardDigitalWorkersMemberRoleStats {
  managers: number;
  workers: number;
}

export interface DeDashboardDigitalWorkersStreamAnomalyStats {
  invalidOrMissingMessages: number;
  protocolParseFailedAudits: number;
  converterStageParseFailed?: number;
  unresolvedProtocolPending: number;
  streamAnomalyTotal: number;
}

export interface DeDashboardDigitalWorkersRiskCoverage {
  withMonitor: number;
  total: number;
  rate: number;
}

export interface DeDashboardDigitalWorkersOfflineAlert {
  agentId: string;
  label: string;
  activeStepCount: number;
}

export interface DeDashboardDigitalWorkersRoleDuration {
  role: string;
  count: number;
  averageSeconds: number | null;
  medianSeconds: number | null;
}

export interface DeDashboardDigitalWorkersResponseTimeSection {
  buckets: DeResponseTimeBucket[];
  byAgent: Record<string, DeResponseTimeBucket[]>;
}

export interface DeDashboardDigitalWorkersExecutionSummary {
  label: string;
  stepSuccessRate: number | null;
  averageDurationSeconds: number | null;
  pendingStepCount: number;
}

export interface DeDashboardDigitalWorkersSnapshot {
  catalog: DeDashboardDigitalWorkersCatalogStats;
  agents: DeDashboardDigitalWorkersAgentRow[];
  busiestAgents: DeDashboardOverviewBreakdownItem[];
  lowActivityAgents: DeDashboardOverviewBreakdownItem[];
  lowActivityRecentDays: number;
  memberRoles: DeDashboardDigitalWorkersMemberRoleStats;
  riskCoverage: DeDashboardDigitalWorkersRiskCoverage;
  streamAnomalies: DeDashboardDigitalWorkersStreamAnomalyStats;
  durationByRole: DeDashboardDigitalWorkersRoleDuration[];
  offlineAlerts: DeDashboardDigitalWorkersOfflineAlert[];
  responseTime: DeDashboardDigitalWorkersResponseTimeSection;
  executionSummary: DeDashboardDigitalWorkersExecutionSummary;
  generatedAt: string;
}

export interface DeDashboardHumanInLoopPendingTotals {
  unresolved: number;
  resolved: number;
  resolutionRate: number | null;
  overdueUnresolved: number;
  withResolutionFiles: number;
  averagePerEvent: number | null;
}

export interface DeDashboardHumanInLoopPendingBreakdownSlice {
  byStatus: DeDashboardOverviewBreakdownItem[];
  byActionType: DeDashboardOverviewBreakdownItem[];
  bySource: DeDashboardOverviewBreakdownItem[];
}

export interface DeDashboardHumanInLoopPendingBreakdown {
  unresolved: DeDashboardHumanInLoopPendingBreakdownSlice;
  all: DeDashboardHumanInLoopPendingBreakdownSlice;
}

export interface DeDashboardHumanInLoopResolutionDuration {
  averageSeconds: number | null;
  p90Seconds: number | null;
}

export interface DeDashboardHumanInLoopBacklogTrendPoint {
  date: string;
  createdCount: number;
  openEndOfDay: number;
}

export interface DeDashboardHumanInLoopBacklogTrend {
  recent7Days: DeDashboardHumanInLoopBacklogTrendPoint[];
  recent30Days: DeDashboardHumanInLoopBacklogTrendPoint[];
}

export interface DeDashboardHumanInLoopGuidanceTotals {
  queued: number;
  delivered: number;
  resumedWithGuidance: number;
}

export interface DeDashboardHumanInLoopGuidanceWindowCounts {
  queued: number;
  delivered: number;
  resumedWithGuidance: number;
}

export interface DeDashboardHumanInLoopGuidanceStats {
  totals: DeDashboardHumanInLoopGuidanceTotals;
  timeWindow: Record<string, DeDashboardHumanInLoopGuidanceWindowCounts>;
}

export interface DeDashboardHumanInLoopHumanConfirmationTotals {
  emailsSent: number;
  emailsSkipped: number;
  emailsFailed: number;
}

export interface DeDashboardHumanInLoopHumanConfirmationWindowCounts {
  emailsSent: number;
  emailsSkipped: number;
  emailsFailed: number;
}

export interface DeDashboardHumanInLoopHumanConfirmationStats {
  totals: DeDashboardHumanInLoopHumanConfirmationTotals;
  timeWindow: Record<string, DeDashboardHumanInLoopHumanConfirmationWindowCounts>;
}

export interface DeDashboardHumanInLoopCollaborationStats {
  distinctCollaboratorUsers: number;
  averageCollaboratorsPerEvent: number | null;
  userMentionMessageCount: number;
}

export interface DeDashboardHumanInLoopSnapshot {
  scopeEventCount: number;
  overdueHours: number;
  pendingTotals: DeDashboardHumanInLoopPendingTotals;
  pendingBreakdown: DeDashboardHumanInLoopPendingBreakdown;
  resolutionDuration: DeDashboardHumanInLoopResolutionDuration;
  pendingBacklogTrend: DeDashboardHumanInLoopBacklogTrend;
  userGuidance: DeDashboardHumanInLoopGuidanceStats;
  humanConfirmation: DeDashboardHumanInLoopHumanConfirmationStats;
  collaboration: DeDashboardHumanInLoopCollaborationStats;
  generatedAt: string;
}

export interface DeDashboardRiskComplianceAssessmentTotals {
  total: number;
  shouldBlockCount: number;
  blockRate: number | null;
  highRiskEventCount: number;
  findingsTotal: number;
  avgFindingsPerAssessment: number | null;
  attentionCount: number;
  requiredHumanActionsCount: number;
  finalReviewPassRate: number | null;
  finalReviewTotal: number;
}

export interface DeDashboardRiskComplianceTrendPoint {
  date: string;
  assessmentCount: number;
  highCriticalCount: number;
}

export interface DeDashboardRiskComplianceTrend {
  recent7Days: DeDashboardRiskComplianceTrendPoint[];
  recent30Days: DeDashboardRiskComplianceTrendPoint[];
}

export interface DeDashboardRiskComplianceLifecycleCrossTabRow {
  level: string;
  levelLabel: string;
  countsByLifecycle: Record<string, number>;
}

export interface DeDashboardRiskComplianceLifecycleCrossTab {
  lifecycleColumns: DeDashboardOverviewBreakdownItem[];
  rows: DeDashboardRiskComplianceLifecycleCrossTabRow[];
}

export interface DeDashboardRiskComplianceFlowInterruption {
  unresolvedRiskPending: number;
  historicalRiskPending: number;
  planningBlockedByRiskAudit: number;
}

export interface DeDashboardRiskComplianceAuditCounts {
  riskProtocolParseFailed: number;
  planningBlockedByRisk: number;
}

export interface DeDashboardRiskComplianceRepeatEventItem {
  eventId: string;
  title: string;
  count: number;
}

export interface DeDashboardRiskComplianceRepeatAssessment {
  eventsWithMultiple: number;
  topEvents: DeDashboardRiskComplianceRepeatEventItem[];
}

export interface DeDashboardRiskComplianceSnapshot {
  scopeEventCount: number;
  assessmentTotals: DeDashboardRiskComplianceAssessmentTotals;
  levelBreakdown: DeDashboardOverviewBreakdownItem[];
  stageBreakdown: DeDashboardOverviewBreakdownItem[];
  riskTrend: DeDashboardRiskComplianceTrend;
  lifecycleCrossTab: DeDashboardRiskComplianceLifecycleCrossTab;
  flowInterruption: DeDashboardRiskComplianceFlowInterruption;
  auditCounts: DeDashboardRiskComplianceAuditCounts;
  monitorAgentBreakdown: DeDashboardOverviewBreakdownItem[];
  repeatAssessment: DeDashboardRiskComplianceRepeatAssessment;
  generatedAt: string;
}

export interface DeDashboardCollaborationFilesMessageTotals {
  totalCount: number;
  userTextCount: number;
  agentCount: number;
  planningCount: number;
}

export interface DeDashboardCollaborationFilesMessageTrendPoint {
  date: string;
  messageCount: number;
}

export interface DeDashboardCollaborationFilesMessageTrend {
  recent7Days: DeDashboardCollaborationFilesMessageTrendPoint[];
  recent30Days: DeDashboardCollaborationFilesMessageTrendPoint[];
}

export interface DeDashboardCollaborationFilesMessageActivity {
  averageMessagesPerEvent: number;
  activeConversationEventCount: number;
}

export interface DeDashboardCollaborationFilesFileTotals {
  fileCount: number;
  stagedFileCount: number;
  totalBytes: number;
  averageFilesPerEvent: number;
  largeFileCount: number;
  largeFileThresholdBytes: number;
}

export interface DeDashboardCollaborationFilesNotificationStats {
  totalCount: number;
  unreadCount: number;
  readRate: number;
}

export interface DeDashboardCollaborationFilesCollaborationAudit {
  eventRenameCount: number;
  managerClarificationCount: number;
}

export interface DeDashboardCollaborationFilesSnapshot {
  scopeEventCount: number;
  messageTotals: DeDashboardCollaborationFilesMessageTotals;
  messageKindBreakdown: DeDashboardOverviewBreakdownItem[];
  messageTrend: DeDashboardCollaborationFilesMessageTrend;
  messageActivity: DeDashboardCollaborationFilesMessageActivity;
  fileTotals: DeDashboardCollaborationFilesFileTotals;
  fileExtBreakdown: DeDashboardOverviewBreakdownItem[];
  fileSourceBreakdown: DeDashboardOverviewBreakdownItem[];
  notificationStats: DeDashboardCollaborationFilesNotificationStats;
  notificationKindBreakdown: DeDashboardOverviewBreakdownItem[];
  notificationEmailStatusBreakdown: DeDashboardOverviewBreakdownItem[];
  collaborationAudit: DeDashboardCollaborationFilesCollaborationAudit;
  generatedAt: string;
}
