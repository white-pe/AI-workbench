import type { DeAgentCatalogStatus } from '@/types/dashboard';

export type DeEventStatus = 'in_progress' | 'completed';

export interface DeAgentCatalogItem {
  id: string;
  name: string;
  role: string;
  tag: string;
  description?: string;
  status: DeAgentCatalogStatus;
  statusLabel: string;
  selectable: boolean;
  qwenpawAgentId?: string;
}

export type DeManagerCatalogItem = DeAgentCatalogItem & {
  businessPackage?: string;
  defaultDataSourceId?: string;
};

export type DeRiskMonitorMode = 'off' | 'strict' | 'loose';

export interface DeCreateEventPayload {
  title?: string;
  managerId?: string;
  agentIds?: string[];
  guideDraft?: boolean;
  dataSourceId?: string;
  riskMonitorMode?: DeRiskMonitorMode;
  autoProceedEnabled?: boolean;
}

export interface DeUserSummary {
  userId: number;
  nickName: string;
  email?: string | null;
  deptId?: number | null;
}

export interface DeSubmitGuidePayload {
  title?: string;
  managerId: string;
  agentIds: string[];
  text: string;
  dataSourceId?: string;
  participantUserIds?: number[];
  riskMonitorMode?: DeRiskMonitorMode;
  autoProceedEnabled?: boolean;
}

export interface DeGuideSubmitResponse {
  summary: DeEventSummary;
  message: DeMessageUserText;
  delivery: DeUserMessageDelivery;
}

export type DeRightTabId = 'members' | 'workflow' | 'files';

export interface DeEventSummary {
  id: string;
  title: string;
  lifecycle: string;
  status: DeEventStatus;
  statusLabel?: string;
  createdAt: string;
  updatedAt?: string;
  /** @deprecated Prefer lifecycle === 'awaiting_acceptance' */
  acceptanceEligible?: boolean;
  createdByUserId?: number | null;
  hasPendingHumanAction?: boolean;
  folderId?: string | null;
  dataSourceId?: string | null;
  riskMonitorMode?: DeRiskMonitorMode;
  autoProceedEnabled?: boolean;
}

export interface DeEventFolder {
  id: string;
  name: string;
  sortOrder: number;
  eventIds: string[];
}

export interface DeEventFolderLayout {
  folders: DeEventFolder[];
}

export interface DeNotificationItem {
  id: string;
  eventId: string;
  pendingActionId: string;
  kind: string;
  title: string;
  summary: string;
  emailStatus: 'skipped' | 'sent' | 'failed' | string;
  read: boolean;
  createdAt: string;
  readAt?: string | null;
}

export interface DeNotificationListResponse {
  items: DeNotificationItem[];
  unreadCount: number;
}

export interface DeUserSettings {
  userId?: number | null;
  nickName?: string | null;
  email?: string | null;
  tenantId?: string | null;
  deptId?: number | null;
  notifyEmailEnabled: boolean;
  notifyCollabEmailEnabled?: boolean;
  notifyWebEnabled: boolean;
}

export type DeWorkflowRunStatus =
  | 'pending'
  | 'running'
  | 'paused'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface DeWorkflowRunView {
  runId: string;
  status: DeWorkflowRunStatus;
  error?: string | null;
  endedAt?: string | null;
  converterPipeline?: boolean;
}

export type DeMentionBlockReason = 'executing' | 'not_started' | 'self';

export interface DeMember {
  id: string;
  name: string;
  role: string;
  tag: string;
  online?: boolean;
  mentionable?: boolean;
  mentionBlockReason?: DeMentionBlockReason | null;
}

export type DeWorkflowStepState = 'done' | 'active' | 'pending' | 'skipped';

export interface DeWorkflowEdge {
  fromNodeId: string;
  toNodeId: string;
  kind?: 'normal' | 'condition' | 'rollback';
  condition?: string | null;
  label?: string | null;
}

export interface DeWorkflowStep {
  id: string;
  time: string;
  title: string;
  desc: string;
  role: string;
  state: DeWorkflowStepState;
  nodeId?: string;
  agentId?: string;
  statusLabel?: string;
  startedAt?: string;
  completedAt?: string;
  latestOutput?: string;
  messageId?: string;
}

export type DeHumanActionType =
  | 'confirm'
  | 'select'
  | 'input'
  | 'upload'
  | 'review'
  | 'fix_config'
  | 'retry';

export type DeHumanActionSource = 'agent_result' | 'requires_human_review' | 'system_error';

export type DeAvailableAction =
  | 'resolve'
  | 'upload_file'
  | 'fix_config'
  | 'retry_current_node'
  | 'cancel_execution'
  | 'replan'
  | 'continue';

export type DeQuestionKind = 'flow_gate' | 'business' | 'open';
export type DeResolutionIntent = 'confirm' | 'supplement' | 'select';

export interface DeAgentQuestionChoice {
  label: string;
  resolutionIntent?: DeResolutionIntent;
}

export interface DeAgentQuestion {
  field?: string | null;
  reason: string;
  questionKind?: DeQuestionKind;
  options?: string[];
  choices?: DeAgentQuestionChoice[];
  required?: boolean;
}

export type DeHumanActionResolutionIntent =
  | 'confirm'
  | 'supplement'
  | 'select'
  | 'answer_form';

export interface DeHumanActionAnswerItem {
  questionIndex: number;
  field?: string | null;
  choiceIndex?: number | null;
  label?: string | null;
  text?: string | null;
}

export interface DeHumanActionResolvePayload {
  resolutionIntent: DeHumanActionResolutionIntent;
  questionIndex?: number;
  choiceIndex?: number;
  label?: string;
  detailText?: string | null;
  fileIds?: string[];
  answers?: DeHumanActionAnswerItem[];
}

export interface DeHumanActionResolveResponse {
  userMessageId: string;
  delivery: DeUserMessageDelivery;
}

export interface DeAgentHandoff {
  nextSuggestedNode?: string | null;
  requestedStateAction?: string | null;
  notes?: string;
}

export interface DePendingHumanAction {
  id?: string;
  nodeId?: string;
  agentId?: string;
  status?: string;
  summary?: string;
  questions?: DeAgentQuestion[];
  handoff?: DeAgentHandoff | Record<string, unknown>;
  actionType?: DeHumanActionType | string;
  availableActions?: DeAvailableAction[] | string[];
  source?: DeHumanActionSource | string;
  resolved?: boolean;
  resolutionText?: string | null;
  resolutionFiles?: string[];
  resolvedAt?: string | null;
  createdAt?: string;
  riskAssessmentId?: string;
  riskStage?: string;
}

export type DeRiskCheckStage =
  | 'task_submission'
  | 'planning_review'
  | 'pre_node_execution'
  | 'post_node_execution'
  | 'execution_retry'
  | 'workflow_exception'
  | 'final_review';

export type DeRiskAssessmentLevel = 'none' | 'low' | 'medium' | 'high' | 'critical';

export interface DeRiskFinding {
  riskType: 'prohibited_content' | 'information_fraud' | 'process_risk' | 'system_risk';
  subType: string;
  riskLevel: Exclude<DeRiskAssessmentLevel, 'none'>;
  target?: string;
  evidence?: string;
  reason?: string;
  recommendedAction?: string;
}

export interface DeRiskAssessment {
  id: string;
  type: 'risk_assessment';
  stage: DeRiskCheckStage;
  monitorAgent?: string;
  monitorAgentId: string;
  overallRiskLevel: DeRiskAssessmentLevel;
  shouldBlock: boolean;
  summary: string;
  findings: DeRiskFinding[];
  checkedScopes: Array<
    'prohibited_content' | 'information_fraud' | 'process_risk' | 'system_risk'
  >;
  createdAt: string;
  target?: Record<string, unknown>;
}

export type DeFileSource = 'upload' | 'artifact' | 'generated';

export type DeSendFileIngestStatus = 'loading' | 'done' | 'failed';

export interface DeSendFileIngestState {
  status: DeSendFileIngestStatus;
  eventId: string;
  messageId: string;
  artifactRef: string;
  name: string;
  mimeType?: string;
  toolCallId?: string;
  partId?: string;
  errorCode?: string;
  accessUrl?: string;
  file?: DeFileItem;
}

export type DeOssSyncState = 'pending' | 'ready' | 'failed';

export interface DeScreenshotAccessState {
  accessUrl: string;
  fileId?: string;
  ossSyncState?: DeOssSyncState | null;
  signedDownloadUrl?: string | null;
}

export interface DeScreenshotAccessEntry {
  path: string;
  fileId: string;
  accessUrl: string;
  ossSyncState?: DeOssSyncState | null;
  signedDownloadUrl?: string | null;
}

export type DeFileExt = 'doc' | 'pdf' | 'ppt' | 'xls' | 'txt';

export interface DeFileItem {
  id: string;
  name: string;
  who: string;
  when: string;
  size: string;
  ext: DeFileExt;
  mimeType?: string;
  byteSize?: number;
  objectKey?: string;
  artifactRef?: string;
  source?: DeFileSource;
  description?: string;
  accessUrl?: string;
  hiddenFromFileList?: boolean;
  signedDownloadUrl?: string;
  /** @deprecated Public OSS URL no longer expires; field kept for API compatibility. */
  signedUrlExpiresAt?: string;
  ossSyncState?: DeOssSyncState | null;
}

export type ComposerAttachmentStatus = 'uploading' | 'done' | 'error';

export interface ComposerAttachment {
  localKey: string;
  fileName: string;
  size: string;
  status: ComposerAttachmentStatus;
  progress: number;
  fileId?: string;
  errorMessage?: string;
}

export interface DeTextFilePreview {
  name: string;
  mimeType: string;
  content: string;
}

export type DeProtocolParseStatus = 'parsed' | 'missing' | 'invalid';

export interface DeAgentResultPayload {
  type?: 'agent_result';
  status?: string;
  summary?: string;
  needHumanReview?: boolean;
  questions?: DeAgentQuestion[];
  structuredData?: Record<string, unknown>;
  artifacts?: Array<Record<string, unknown>>;
  handoff?: DeAgentHandoff | Record<string, unknown>;
  errors?: string[];
}

interface DeMessageBase {
  id: string;
  at: string;
  author: string;
  authorRole?: string;
}

export interface DeMessagePlanning extends DeMessageBase {
  kind: 'planning';
  description: string;
  planSteps: string[];
  assignees: string[];
  /** Per-step node description from workflowSpec.nodes[] (Worker task boundary). */
  stepDescriptions?: string[];
  /** Per-step human @ display names from workflowSpec.nodes[].mentions */
  stepMentions?: string[][];
  riskReview: string;
}

export type DeStreamPartType = 'text' | 'thought' | 'tool_call' | 'tool_result' | 'status' | 'error';

export interface DeStreamPart {
  id: string;
  type: DeStreamPartType;
  title?: string;
  content?: string;
  toolName?: string;
  toolCallId?: string;
  toolInput?: unknown;
  toolOutput?: unknown;
  status?: 'running' | 'done' | 'error';
  sequence: number;
  at: string;
}

export interface DeMessageAgent extends DeMessageBase {
  kind: 'agent';
  summary: string;
  statusLabel: string;
  status: 'running' | 'done' | 'pending';
  actorType?: 'manager' | 'agent';
  nodeId?: string;
  agentId?: string;
  streamParts?: DeStreamPart[];
  displayText?: string;
  protocolPayload?: DeAgentResultPayload | Record<string, unknown>;
  protocolParseStatus?: DeProtocolParseStatus;
  executionPhase?: 'worker' | 'converter';
  linkedMessageId?: string;
  mentions?: DeMessageMention[];
}

export interface DeMessageSummary extends DeMessageBase {
  kind: 'summary';
  title: string;
  body: string;
  deadline?: string;
  mentionAll?: boolean;
  requiresAcceptance?: boolean;
}

export interface DeMessageMention {
  targetKind: 'manager' | 'agent' | 'user';
  targetId: string;
  displayName: string;
  spanStart?: number | null;
  spanEnd?: number | null;
}

export interface DeMessageUserText extends DeMessageBase {
  kind: 'user_text';
  text: string;
  mentions?: DeMessageMention[];
  fileIds?: string[];
}

export type DeMessage =
  | DeMessagePlanning
  | DeMessageAgent
  | DeMessageSummary
  | DeMessageUserText;

export type DeUserMessageDeliveryMode =
  | 'planning'
  | 'planning_revision'
  | 'agent_guidance'
  | 'queued'
  | 'plain'
  | 'direct_agent';

export interface DeUserMessageDelivery {
  mode: DeUserMessageDeliveryMode;
  status: 'scheduled' | 'delivered' | 'queued' | 'saved';
  targetNodeId?: string | null;
  targetAgentId?: string | null;
  targetAgentName?: string | null;
  targetKind?: 'manager' | 'agent' | null;
  ignoredMentions?: DeMessageMention[];
  message?: string | null;
}

export interface DeUserMessageResponse {
  message: DeMessageUserText;
  delivery: DeUserMessageDelivery;
}

/** Summary + members + execution metadata from GET /events/{id} (split read). */
export interface DeEventDetailCore extends DeEventSummary {
  members: DeMember[];
  pendingHumanActions?: DePendingHumanAction[];
  planningMessageId?: string | null;
  lastWorkflowRun?: DeWorkflowRunView | null;
  planningError?: string | null;
}

export interface DeEventWorkflowFragment {
  workflow: DeWorkflowStep[];
  workflowEdges?: DeWorkflowEdge[];
}

export interface DeEventDetail {
  members: DeMember[];
  workflow: DeWorkflowStep[];
  workflowEdges?: DeWorkflowEdge[];
  files: DeFileItem[];
  messages: DeMessage[];
  pendingHumanActions?: DePendingHumanAction[];
  riskAssessments?: DeRiskAssessment[];
  stagedFiles?: DeFileItem[];
  /** Active manager_plan agent message id (confirm planning). */
  planningMessageId?: string | null;
  lastWorkflowRun?: DeWorkflowRunView | null;
  planningError?: string | null;
}
