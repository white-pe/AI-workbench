import type {
  DeAgentQuestion,
  DeAgentQuestionChoice,
  DeAgentResultPayload,
  DeAvailableAction,
  DeFileItem,
  DeFileSource,
  DeMember,
  DeMessage,
  DeMessageAgent,
  DeMessagePlanning,
  DePendingHumanAction,
  DeSendFileIngestState,
  DeStreamPart,
  DeWorkflowRunView,
  DeWorkflowStep,
  DeEventDetail
} from '@/types/workbench';
import { resolveToolDisplayName } from '@/utils/agentToolLabels';
import { isPreExecutionLifecycle } from '@/utils/eventLifecycle';
import { resolveUserMentionLabel } from '@/utils/mentionTargets';
import {
  collectSendFileNamesFromStreamParts,
  extractSendFileNamesFromPayload,
  sendFileArtifactHintsFromToolParts,
  type SendFileArtifactHint
} from '@/utils/sendFileArtifacts';
import { resolveSendFileIngestKey, sendFileIngestKey } from '@/utils/sendFileIngest';

/** Active workflow steps with these labels are paused for user input, not streaming. */
export const WORKFLOW_STEP_LABELS_AWAITING_USER = new Set([
  '待用户处理',
  '执行失败',
  '执行受阻'
]);

export function isWorkflowStepAwaitingUser(step: DeWorkflowStep): boolean {
  return (
    step.state === 'active' &&
    WORKFLOW_STEP_LABELS_AWAITING_USER.has((step.statusLabel ?? '').trim())
  );
}

export function isAgentActivelyExecuting(
  detail: DeEventDetail,
  lifecycle?: string
): boolean {
  if (detail.pendingHumanActions?.some((action) => !action.resolved)) {
    return false;
  }

  const preExecution = isPreExecutionLifecycle(lifecycle);
  const hasRunningStep = detail.workflow.some(
    (step) => step.state === 'active' && !isWorkflowStepAwaitingUser(step)
  );
  if (hasRunningStep) return true;

  return detail.messages.some(
    (message) =>
      message.kind === 'agent' &&
      message.status === 'running' &&
      !(preExecution && message.actorType === 'manager')
  );
}

/** @deprecated Fixed id replaced by per-turn msg-agent-{eventId}-{ts}. */
export function managerStreamMessageId(eventId: string): string {
  return `msg-manager-stream-${eventId}`;
}

export type AgentPresentation =
  | 'manager_plan'
  | 'manager_clarification'
  | 'agent_result'
  | 'streaming'
  | 'invalid'
  | 'plain';

export function resolveAgentPresentation(message: DeMessageAgent): AgentPresentation {
  if (message.status === 'running') return 'streaming';
  const payload = message.protocolPayload as Record<string, unknown> | undefined;
  const payloadType = payload?.type;
  if (payloadType === 'manager_plan') return 'manager_plan';
  if (payloadType === 'manager_clarification') return 'manager_clarification';
  if (payloadType === 'agent_result') return 'agent_result';
  if (message.protocolParseStatus === 'invalid') return 'invalid';
  if (message.protocolParseStatus === 'parsed' && payloadType) return 'plain';
  return 'plain';
}

/** Project manager_plan protocol on an agent message into planning card fields. */
export function managerPlanViewFromAgent(
  message: DeMessageAgent,
  members: DeMember[] = []
): DeMessagePlanning | null {
  const payload = message.protocolPayload as Record<string, unknown> | undefined;
  if (!payload || payload.type !== 'manager_plan') return null;
  const spec = payload.workflowSpec as {
    nodes?: Array<{
      kind?: string;
      title?: string;
      description?: string;
      agent_name?: string;
      mentions?: Array<{ targetKind?: string; targetId?: string; displayName?: string }>;
    }>;
  } | undefined;
  const agentNodes = (spec?.nodes ?? []).filter((node) => node.kind === 'agent');
  return {
    id: message.id,
    kind: 'planning',
    at: message.at,
    author: message.author,
    authorRole: message.authorRole,
    description: String(payload.planningText ?? message.displayText ?? ''),
    planSteps: agentNodes.map((node) => String(node.title ?? '')),
    stepDescriptions: agentNodes.map((node) => String(node.description ?? '').trim()),
    assignees: agentNodes.map((node) => String(node.agent_name ?? '')),
    stepMentions: agentNodes.map((node) =>
      (node.mentions ?? [])
        .map((m) => resolveUserMentionLabel(m, members))
        .filter((name): name is string => Boolean(name))
    ),
    riskReview: String(payload.riskReview ?? '')
  };
}

/** First character of display name for message avatars (all card types). */
export function messageAuthorInitial(author: string): string {
  const trimmed = author.trim();
  return trimmed.slice(0, 1) || '?';
}

export function isManagerMessage(
  actorType?: DeMessageAgent['actorType'],
  authorRole?: string
): boolean {
  if (actorType === 'manager') return true;
  return authorRole?.trim().toLowerCase() === 'manager';
}

/** Manager planning/clarification card — not converter-phase protocol cards. */
export function isManagerPlanningCard(message: DeMessageAgent): boolean {
  return message.actorType === 'manager' && message.executionPhase !== 'converter';
}

export function managerClarificationTextFromAgent(
  message: DeMessageAgent
): string {
  const payload = message.protocolPayload as
    | { type?: string; clarificationText?: string }
    | undefined;
  if (!payload || payload.type !== 'manager_clarification') return '';
  return String(payload.clarificationText ?? '').trim();
}

/** Role pill text, e.g. Manager — shared by planning, summary, and agent cards. */
export function messageRoleTagText(
  authorRole?: string,
  actorType?: DeMessageAgent['actorType']
): string | null {
  const label =
    authorRole?.trim() ||
    (actorType === 'manager' ? 'Manager' : actorType === 'agent' ? 'Agent' : '');
  return label || null;
}

export interface MessageFeedLayout {
  visibleMessages: DeMessage[];
}

/** Chronological feed: each message row renders on its own (legacy kind=planning still listed). */
export function buildMessageFeedLayout(messages: DeMessage[]): MessageFeedLayout {
  return {
    visibleMessages: messages.filter((message) => message.kind !== 'summary')
  };
}

/** Latest manager_plan agent message, or legacy planning row (load order). */
export function resolveActivePlanMessageId(
  messages: DeMessage[],
  planningMessageId?: string | null
): string | null {
  if (planningMessageId) return planningMessageId;
  for (let i = messages.length - 1; i >= 0; i--) {
    const message = messages[i];
    if (message.kind === 'agent' && message.actorType === 'manager') {
      const payload = message.protocolPayload as Record<string, unknown> | undefined;
      if (payload?.type === 'manager_plan') return message.id;
    }
  }
  for (let i = messages.length - 1; i >= 0; i--) {
    if (messages[i].kind === 'planning') return messages[i].id;
  }
  return null;
}

/** Whether this row is the plan the user may confirm (not a superseded revision). */
export function isActivePlanningMessage(
  message: DeMessage,
  messages: DeMessage[],
  planningMessageId: string | null | undefined,
  lifecycleAllowsConfirm: boolean
): boolean {
  const activeId = resolveActivePlanMessageId(messages, planningMessageId);
  if (!activeId || message.id !== activeId) return false;
  if (message.kind === 'planning') return lifecycleAllowsConfirm;
  if (message.kind === 'agent') {
    return resolveAgentPresentation(message) === 'manager_plan' && lifecycleAllowsConfirm;
  }
  return false;
}

/**
 * Superseded plan from an earlier revision. Never shown during WS race before lifecycle catches up.
 */
export function isHistoricalPlanningMessage(
  message: DeMessage,
  messages: DeMessage[],
  planningMessageId: string | null | undefined,
  lifecycleAllowsConfirm: boolean
): boolean {
  if (!lifecycleAllowsConfirm) return false;
  if (message.kind === 'planning') {
    return !isActivePlanningMessage(message, messages, planningMessageId, true);
  }
  if (message.kind === 'agent') {
    return (
      resolveAgentPresentation(message) === 'manager_plan' &&
      !isActivePlanningMessage(message, messages, planningMessageId, true)
    );
  }
  return false;
}

export const PROTOCOL_RETRY_PART_TITLE = 'protocol_retry';

export function humanActionSourceLabel(source?: string): string {
  switch (source) {
    case 'requires_human_review':
      return '节点验收';
    case 'system_error':
      return '系统异常';
    case 'protocol_parse_failed':
      return '输出格式异常';
    case 'agent_result':
    default:
      return '智能体请求';
  }
}

export function humanActionStatusLabel(status?: string): string {
  switch (status) {
    case 'NEED_HUMAN':
      return '待确认';
    case 'BLOCKED':
      return '执行受阻';
    case 'FAILED':
      return '执行失败';
    default:
      return status ?? '待处理';
  }
}

/** Map a pending human action onto the latest pending Agent message for the same node. */
export function pendingHumanActionForAgentMessage(
  message: DeMessageAgent,
  actions: DePendingHumanAction[] | undefined,
  visibleMessages: DeMessage[]
): DePendingHumanAction | undefined {
  if (!actions?.length || !message.nodeId || message.status !== 'pending') {
    return undefined;
  }

  const action = actions.find((item) => !item.resolved && item.nodeId === message.nodeId);
  if (!action) return undefined;

  const pendingOnNode = visibleMessages.filter(
    (item): item is DeMessageAgent =>
      item.kind === 'agent' && item.status === 'pending' && item.nodeId === message.nodeId
  );
  const latest = pendingOnNode[pendingOnNode.length - 1];
  if (!latest || latest.id !== message.id) return undefined;

  return action;
}

/** Short time for right sidebar file rows (e.g. "14:28"). */
export function formatSidebarTime(when: string): string {
  const trimmed = when.trim();
  const match = trimmed.match(/(\d{1,2}):(\d{2})(?::\d{2})?/);
  if (match) return `${match[1].padStart(2, '0')}:${match[2]}`;
  if (trimmed.length <= 8) return trimmed;
  return trimmed.slice(-5);
}

export function fileSourceLabel(source?: DeFileSource): string {
  switch (source) {
    case 'artifact':
      return '节点交付物';
    case 'generated':
      return '系统生成';
    case 'upload':
    default:
      return '用户上传';
  }
}

export function availableActionLabel(action: string): string {
  switch (action) {
    case 'resolve':
      return '在输入框说明处理结果后发送';
    case 'upload_file':
      return '上传补充材料';
    case 'fix_config':
      return '检查配置或权限后重试';
    case 'retry_current_node':
      return '补充说明并重试本节点';
    case 'cancel_execution':
      return '终止当前执行';
    case 'replan':
      return '终止后重新规划流程';
    case 'continue':
      return '确认后继续';
    default:
      return action;
  }
}

export function needsDetailRefreshFromStream(status: string, statusLabel: string): boolean {
  if (status === 'pending') return true;
  return /待用户|受阻|失败/.test(statusLabel);
}

const INCOMPLETE_FENCE_TAIL_PATTERNS: RegExp[] = [
  /```(?:json)?\s*[\s\S]*$/i,
  /```\s*$/i,
  /```j(?:s(?:o(?:n)?)?)?\s*$/i,
  /\n{2,}\s*json\s*$/i,
  /(?<=[。．.!?])\s*json\s*$/i
];
const FENCED_JSON_RE = /```(?:json)?\s*([\s\S]*?)\s*```/gi;
const DISPLAY_PREVIEW_MAX_LEN = 500;

export function stripIncompleteProtocolTail(text: string): string {
  if (!text) return '';
  let cleaned = text;
  for (const pattern of INCOMPLETE_FENCE_TAIL_PATTERNS) {
    cleaned = cleaned.replace(pattern, '').trimEnd();
  }
  return cleaned;
}

function extractJsonObjects(text: string): string[] {
  const objects: string[] = [];
  let depth = 0;
  let start: number | null = null;
  let inString = false;
  let escaped = false;

  for (let idx = 0; idx < text.length; idx += 1) {
    const char = text[idx];
    if (inString) {
      if (escaped) {
        escaped = false;
      } else if (char === '\\') {
        escaped = true;
      } else if (char === '"') {
        inString = false;
      }
      continue;
    }

    if (char === '"') {
      inString = true;
      continue;
    }
    if (char === '{') {
      if (depth === 0) start = idx;
      depth += 1;
    } else if (char === '}' && depth > 0) {
      depth -= 1;
      if (depth === 0 && start !== null) {
        objects.push(text.slice(start, idx + 1));
        start = null;
      }
    }
  }
  return objects;
}

export function looksLikeProtocolJson(text: string): boolean {
  const lowered = text.toLowerCase();
  return (
    lowered.includes('"agent_result"') ||
    lowered.includes('"manager_plan"') ||
    (text.trim().startsWith('{') &&
      (lowered.includes('"status"') ||
        lowered.includes('"summary"') ||
        lowered.includes('"structureddata"') ||
        lowered.includes('"planningtext"') ||
        lowered.includes('"workflowspec"')))
  );
}

/** Human-readable text before the first protocol JSON block. */
export function extractProseBeforeProtocol(text: string): string {
  if (!text?.trim()) return '';

  const fenced = [...text.matchAll(FENCED_JSON_RE)];
  if (fenced.length > 0 && fenced[0].index !== undefined) {
    return text.slice(0, fenced[0].index).trim();
  }

  for (const raw of extractJsonObjects(text)) {
    const idx = text.indexOf(raw);
    if (idx >= 0) {
      const candidate = text.slice(0, idx).trim();
      if (candidate) return candidate;
    }
  }

  const stripped = text.trim();
  if (stripped.startsWith('{') && looksLikeProtocolJson(stripped)) return '';
  return stripped;
}

function protocolBodySummaryFallback(
  payload: DeAgentResultPayload | Record<string, unknown> | null | undefined
): string {
  if (!payload || typeof payload !== 'object') return '';
  const type = (payload as { type?: string }).type;
  if (type === 'agent_result') {
    const summary = (payload as DeAgentResultPayload).summary?.trim();
    return summary || '节点执行完成。';
  }
  if (type === 'manager_clarification') {
    return String((payload as { clarificationText?: string }).clarificationText ?? '').trim();
  }
  if (type === 'manager_plan') {
    return (
      String((payload as { planningText?: string }).planningText ?? '').trim() ||
      '已完成任务理解与意图链编排。'
    );
  }
  return '';
}

/** Card body from CoPaw message stream; hides protocol JSON. */
export function messageBodyForCardDisplay(
  text: string,
  parsedPayload?: DeAgentResultPayload | Record<string, unknown> | null,
  options?: { allowSummaryFallback?: boolean; rawPassthrough?: boolean }
): string {
  if (options?.rawPassthrough) {
    return text ?? '';
  }
  const prose = extractProseBeforeProtocol(stripIncompleteProtocolTail(text));
  if (prose) return prose;
  if (options?.allowSummaryFallback) {
    return protocolBodySummaryFallback(parsedPayload);
  }
  return '';
}

export function sanitizeStreamTextForDisplay(
  text: string,
  parsedResult?: DeAgentResultPayload | null
): string {
  if (parsedResult) {
    const summary = parsedResult.summary?.trim();
    if (summary) return summary;
    return '节点执行完成。';
  }

  const prose = extractProseBeforeProtocol(text);
  if (prose) return prose;

  const stripped = (text || '').trim();
  if (!stripped) return '（无文本输出）';
  if (looksLikeProtocolJson(stripped)) return '（执行结果见下方）';
  if (stripped.length <= DISPLAY_PREVIEW_MAX_LEN) return stripped;
  return `${stripped.slice(0, DISPLAY_PREVIEW_MAX_LEN)}…`;
}

function shouldShowProtocolPanel(_message: DeMessageAgent): boolean {
  return false;
}

export function shouldUseRawTextPassthrough(
  message: DeMessageAgent,
  run?: DeWorkflowRunView | null
): boolean {
  if (message.actorType !== 'agent') return false;
  if (message.executionPhase === 'converter') return false;
  if (message.executionPhase === 'worker') return true;
  if (message.status === 'running') return true;
  if (!message.executionPhase && !run?.converterPipeline) return true;
  return Boolean(run?.converterPipeline);
}

export function resolveHumanRequestForAgentMessage(
  message: DeMessageAgent,
  pendingAction?: DePendingHumanAction
): DePendingHumanAction | undefined {
  if (pendingAction) return pendingAction;
  if (message.executionPhase !== 'converter') return undefined;
  const payload = asAgentResultPayload(message.protocolPayload);
  if (payload?.status !== 'NEED_HUMAN' || !payload.questions?.length) return undefined;
  return {
    status: payload.status,
    summary: payload.summary,
    questions: payload.questions,
    source: 'agent_result'
  };
}

export function questionChoicesForDisplay(question: DeAgentQuestion): DeAgentQuestionChoice[] {
  if (question.choices?.length) {
    return question.choices.map((c) => ({
      label: c.label,
      resolutionIntent: c.resolutionIntent ?? 'select'
    }));
  }
  return (question.options ?? []).map((label) => ({
    label,
    resolutionIntent: 'select' as const
  }));
}

export function choiceRequiresDetailText(label: string): boolean {
  return /其他|手动/.test(label);
}

export function streamTextFromParts(message: DeMessageAgent): string {
  const textPart = message.streamParts?.find((part) => part.type === 'text');
  return textPart?.content ?? '';
}

/** All text segments in sequence (converter worker multi-segment stream). */
export function streamAllTextFromParts(message: DeMessageAgent): string {
  const parts = (message.streamParts ?? []).filter((part) => part.type === 'text');
  if (!parts.length) return '';
  return [...parts]
    .sort((a, b) => a.sequence - b.sequence)
    .map((part) => part.content ?? '')
    .join('');
}

export function streamMessageBody(message: DeMessageAgent): string {
  return streamTextFromParts(message);
}

export function isRiskMonitorMessage(message: DeMessageAgent): boolean {
  return (
    message.nodeId?.startsWith('risk:') ||
    message.authorRole?.includes('风险监控') ||
    message.authorRole?.toLowerCase() === 'risk_monitor'
  );
}

export function agentBodyPlaceholder(message: DeMessageAgent): string {
  if (isRiskMonitorMessage(message)) return '审查中';
  return message.actorType === 'manager' ? '规划中' : '执行中';
}

export type AgentStreamTimelineKind =
  | 'thought'
  | 'tool'
  | 'text'
  | 'status'
  | 'system_retry'
  | 'protocol'
  | 'protocol_invalid';

export interface AgentStreamTimelineItem {
  id: string;
  kind: AgentStreamTimelineKind;
  sequence: number;
  part?: DeStreamPart;
  toolCall?: DeStreamPart;
  toolResult?: DeStreamPart;
}

function pairToolResult(
  parts: DeStreamPart[],
  callIndex: number,
  call: DeStreamPart,
  consumed: Set<string>
): DeStreamPart | undefined {
  if (call.toolCallId) {
    const matched = parts.find(
      (p) =>
        !consumed.has(p.id) &&
        p.type === 'tool_result' &&
        p.toolCallId === call.toolCallId
    );
    if (matched) return matched;
  }
  const next = parts[callIndex + 1];
  if (next && !consumed.has(next.id) && next.type === 'tool_result') {
    return next;
  }
  return undefined;
}

export function shouldUseInterleavedStreamLayout(message: DeMessageAgent): boolean {
  const presentation = resolveAgentPresentation(message);
  if (presentation === 'manager_plan' || presentation === 'manager_clarification') {
    return false;
  }
  if (message.actorType === 'manager') return false;
  return (message.streamParts?.length ?? 0) > 0;
}

/** 按 sequence 交错排列思考、工具、正文片段与结构化结果。 */
export function buildAgentStreamTimeline(message: DeMessageAgent): AgentStreamTimelineItem[] {
  const items: AgentStreamTimelineItem[] = [];
  const parts = [...(message.streamParts ?? [])].sort((a, b) => a.sequence - b.sequence);
  const consumed = new Set<string>();

  for (let i = 0; i < parts.length; i += 1) {
    const part = parts[i];
    if (consumed.has(part.id)) continue;

    if (part.type === 'text' && (part.content?.trim() || part.status === 'running')) {
      items.push({ id: part.id, kind: 'text', sequence: part.sequence, part });
      continue;
    }

    if (part.type === 'thought' && (part.content?.trim() || part.status === 'running')) {
      items.push({ id: part.id, kind: 'thought', sequence: part.sequence, part });
      continue;
    }

    if (part.type === 'tool_call') {
      const result = pairToolResult(parts, i, part, consumed);
      consumed.add(part.id);
      if (result) consumed.add(result.id);
      const sequence = result
        ? Math.min(part.sequence, result.sequence)
        : part.sequence;
      items.push({
        id: part.toolCallId ? `tool-${part.toolCallId}` : part.id,
        kind: 'tool',
        sequence,
        toolCall: part,
        toolResult: result
      });
      continue;
    }

    if (part.type === 'tool_result') {
      consumed.add(part.id);
      items.push({
        id: part.toolCallId ? `tool-${part.toolCallId}` : part.id,
        kind: 'tool',
        sequence: part.sequence,
        toolResult: part
      });
      continue;
    }

    if (part.type === 'status' && part.title === PROTOCOL_RETRY_PART_TITLE) {
      items.push({ id: part.id, kind: 'system_retry', sequence: part.sequence, part });
      continue;
    }

    if (part.type === 'status' || part.type === 'error') {
      items.push({ id: part.id, kind: 'status', sequence: part.sequence, part });
    }
  }

  const maxSeq = items.reduce((max, item) => Math.max(max, item.sequence), 0);
  if (shouldShowProtocolPanel(message)) {
    items.push({
      id: `${message.id}-protocol`,
      kind: 'protocol',
      sequence: maxSeq + 1
    });
  } else if (
    (message.protocolParseStatus === 'invalid' || message.protocolParseStatus === 'missing') &&
    message.executionPhase !== 'worker'
  ) {
    items.push({
      id: `${message.id}-protocol-invalid`,
      kind: 'protocol_invalid',
      sequence: maxSeq + 1
    });
  }

  return items.sort((a, b) => a.sequence - b.sequence);
}

const PROCESS_TIMELINE_KINDS: AgentStreamTimelineKind[] = [
  'thought',
  'tool',
  'status',
  'system_retry'
];

export function isAgentProcessTimelineKind(kind: AgentStreamTimelineKind): boolean {
  return PROCESS_TIMELINE_KINDS.includes(kind);
}

export function partitionAgentStreamTimeline(items: AgentStreamTimelineItem[]): {
  processItems: AgentStreamTimelineItem[];
  outcomeItems: AgentStreamTimelineItem[];
} {
  const processItems: AgentStreamTimelineItem[] = [];
  const outcomeItems: AgentStreamTimelineItem[] = [];
  for (const item of items) {
    if (isAgentProcessTimelineKind(item.kind)) {
      processItems.push(item);
    } else if (item.kind === 'text') {
      continue;
    } else {
      outcomeItems.push(item);
    }
  }
  return { processItems, outcomeItems };
}

export function partitionInterleavedStreamTimeline(items: AgentStreamTimelineItem[]): {
  streamItems: AgentStreamTimelineItem[];
  footerItems: AgentStreamTimelineItem[];
} {
  const streamItems: AgentStreamTimelineItem[] = [];
  const footerItems: AgentStreamTimelineItem[] = [];
  for (const item of items) {
    if (item.kind === 'protocol' || item.kind === 'protocol_invalid') {
      footerItems.push(item);
    } else {
      streamItems.push(item);
    }
  }
  return { streamItems, footerItems };
}

export function textSegmentDisplayBody(
  part: DeStreamPart,
  message: DeMessageAgent,
  run?: DeWorkflowRunView | null
): string {
  const raw = part.content ?? '';
  if (!raw.trim() && part.status === 'running') {
    return agentBodyPlaceholder(message);
  }
  if (shouldUseRawTextPassthrough(message, run)) {
    return raw;
  }
  return messageBodyForCardDisplay(raw, message.protocolPayload, {
    allowSummaryFallback: false
  });
}

export function toolNameFromTimelineItem(item: AgentStreamTimelineItem): string {
  const part = item.toolCall || item.toolResult;
  return part?.toolName || part?.title || '未命名工具';
}

export function sendFileItemsForToolTimelineItem(
  message: DeMessageAgent,
  files: DeFileItem[],
  item: AgentStreamTimelineItem,
  ingestStates: Record<string, DeSendFileIngestState> = {},
  eventId?: string
): DeFileItem[] {
  if (item.kind !== 'tool') return [];
  const toolName = toolNameFromTimelineItem(item);
  if (toolName !== 'send_file_to_user') return [];

  const names = new Set<string>();
  for (const part of [item.toolCall, item.toolResult]) {
    if (!part) continue;
    for (const payload of [part.toolInput, part.toolOutput]) {
      for (const name of extractSendFileNamesFromPayload(payload)) {
        names.add(name);
      }
    }
  }

  const artifactFiles = files.filter((file) => file.source === 'artifact');
  const matched =
    !names.size
      ? sendFileItemsForMessage(message, files)
      : artifactFiles.filter((file) => names.has(file.name));

  if (!eventId || item.toolResult?.status !== 'done') {
    return matched;
  }

  const hints = sendFileArtifactHintsFromToolParts(item.toolCall, item.toolResult);
  const resolved = [...matched];
  const resolvedNames = new Set(resolved.map((file) => file.name));
  for (const hint of hints) {
    if (resolvedNames.has(hint.name)) continue;
    const state = findSendFileIngestState(eventId, message.id, hint, ingestStates);
    if (state?.status === 'done' && state.file) {
      resolved.push(state.file);
      resolvedNames.add(hint.name);
    }
  }
  return resolved;
}

export interface SendFilePendingItem {
  key: string;
  name: string;
  status: 'loading' | 'failed';
  mimeType?: string;
}

function findSendFileIngestState(
  eventId: string,
  messageId: string,
  hint: SendFileArtifactHint,
  ingestStates: Record<string, DeSendFileIngestState>
): DeSendFileIngestState | undefined {
  const primary = resolveSendFileIngestKey(eventId, messageId, hint.artifactRef, hint.name);
  if (ingestStates[primary]) return ingestStates[primary];
  if (hint.artifactRef) {
    const refKey = sendFileIngestKey(eventId, hint.artifactRef);
    if (ingestStates[refKey]) return ingestStates[refKey];
  }
  return undefined;
}

export function pendingSendFilesForToolTimelineItem(
  message: DeMessageAgent,
  files: DeFileItem[],
  ingestStates: Record<string, DeSendFileIngestState>,
  eventId: string,
  item: AgentStreamTimelineItem
): SendFilePendingItem[] {
  if (item.kind !== 'tool') return [];
  const toolName = toolNameFromTimelineItem(item);
  if (toolName !== 'send_file_to_user') return [];

  const toolResult = item.toolResult;
  if (!toolResult || toolResult.status !== 'done') return [];

  const hints = sendFileArtifactHintsFromToolParts(item.toolCall, item.toolResult);
  const ingestedNames = new Set(
    sendFileItemsForToolTimelineItem(message, files, item, ingestStates, eventId).map(
      (file) => file.name
    )
  );

  const pending: SendFilePendingItem[] = [];
  for (const hint of hints) {
    if (ingestedNames.has(hint.name)) continue;
    const key = resolveSendFileIngestKey(eventId, message.id, hint.artifactRef, hint.name);
    const state = findSendFileIngestState(eventId, message.id, hint, ingestStates);
    if (state?.status === 'done') continue;
    pending.push({
      key,
      name: hint.name,
      status: state?.status === 'failed' ? 'failed' : 'loading',
      mimeType: state?.mimeType
    });
  }
  return pending;
}

export function processTimelineItemSummary(item: AgentStreamTimelineItem): string {
  if (item.kind === 'tool') {
    return `工具 · ${resolveToolDisplayName(toolNameFromTimelineItem(item))}`;
  }
  if (item.kind === 'system_retry') {
    return item.part?.content?.trim() || '自动重试';
  }
  const part = item.part;
  if (!part) return '';
  if (item.kind === 'thought') return '思考';
  return part.title || (part.type === 'error' ? '异常' : '状态');
}

function managerPlanningCardBody(
  message: DeMessageAgent
): string {
  return messageBodyForCardDisplay(streamMessageBody(message), null, {
    allowSummaryFallback: false
  });
}

function runningDisplaySummary(
  message: DeMessageAgent,
  run?: DeWorkflowRunView | null
): string {
  if (isManagerPlanningCard(message)) {
    return agentBodyPlaceholder(message);
  }
  if (shouldUseRawTextPassthrough(message, run)) {
    const raw =
      streamAllTextFromParts(message) || message.displayText?.trim() || '';
    if (raw) return raw;
  }
  const prose = messageBodyForCardDisplay(streamMessageBody(message), null, {
    allowSummaryFallback: false
  });
  if (prose) return prose;
  if (message.executionPhase === 'converter') {
    return '协议转换中…';
  }
  return agentBodyPlaceholder(message);
}

export function agentDisplaySummary(
  message: DeMessageAgent,
  run?: DeWorkflowRunView | null
): string {
  if (message.status === 'running') {
    return runningDisplaySummary(message, run);
  }
  const presentation = resolveAgentPresentation(message);
  if (
    isManagerPlanningCard(message) &&
    (presentation === 'manager_clarification' || presentation === 'manager_plan')
  ) {
    return managerPlanningCardBody(message);
  }
  const fromDisplay = message.displayText?.trim();
  if (fromDisplay) return fromDisplay;
  if (shouldUseRawTextPassthrough(message, run)) {
    const raw = streamAllTextFromParts(message) || message.displayText?.trim() || '';
    if (raw.trim()) return raw;
  }
  const fromStream = messageBodyForCardDisplay(
    streamMessageBody(message),
    message.protocolPayload,
    { allowSummaryFallback: true }
  );
  if (fromStream) return fromStream;
  return '（无文本输出）';
}

export interface StructuredPreviewLine {
  label: string;
  value: string;
}

export function formatStructuredDataPreview(
  data: Record<string, unknown> | undefined,
  depth = 0,
  prefix = ''
): StructuredPreviewLine[] {
  if (!data || depth > 2) return [];
  const lines: StructuredPreviewLine[] = [];
  for (const [key, raw] of Object.entries(data)) {
    const label = prefix ? `${prefix}.${key}` : key;
    if (raw === null || raw === undefined) continue;
    if (typeof raw === 'string' || typeof raw === 'number' || typeof raw === 'boolean') {
      lines.push({ label, value: String(raw) });
      continue;
    }
    if (Array.isArray(raw)) {
      if (raw.every((item) => typeof item === 'string' || typeof item === 'number')) {
        lines.push({ label, value: raw.map(String).join('、') });
      } else {
        lines.push({ label, value: `共 ${raw.length} 项` });
      }
      continue;
    }
    if (typeof raw === 'object') {
      lines.push(...formatStructuredDataPreview(raw as Record<string, unknown>, depth + 1, label));
    }
  }
  return lines;
}

const AGENT_STRUCTURED_OUTPUT_KEYS = [
  'material_intake_report',
  'structured_draft',
  'confirmed_draft',
  'final_draft_preview',
  'internal_review_report',
  'query_candidates',
  'comparisonStatus'
] as const;

/** Top-level structuredData key → section h4 (aligned with backend hoist keys + worker skill §6). */
export const STRUCTURED_DATA_SECTION_LABELS: Record<string, string> = {
  material_intake_report: '材料完整性检查',
  structured_draft: '结构化草稿',
  confirmed_draft: '已确认草稿',
  final_draft_preview: '终稿预览',
  internal_review_report: '内部审查报告',
  query_candidates: '查询候选',
  comparisonStatus: '比对状态',
  rowCount: '行数',
  columnCount: '列数',
  outputFile: '输出文件',
  milestones: '里程碑',
  openQuestions: '待澄清问题'
};

export interface StructuredDataSection {
  key: string;
  title: string;
  lines: StructuredPreviewLine[];
}

/** Limits for flat execution-results display in message cards. */
export const EXECUTION_RESULT_LIMITS = {
  maxSections: 8,
  maxLinesPerSection: 12,
  maxValueChars: 320,
  maxArrayJoinChars: 200
} as const;

export interface StructuredDataSectionsResult {
  sections: StructuredDataSection[];
  truncated: boolean;
}

export function truncateExecutionPreviewValue(
  value: string,
  maxLen: number = EXECUTION_RESULT_LIMITS.maxValueChars
): string {
  const trimmed = value.trim();
  if (trimmed.length <= maxLen) return trimmed;
  return `${trimmed.slice(0, maxLen)}…`;
}

export function structuredDataSectionTitle(key: string): string {
  if (STRUCTURED_DATA_SECTION_LABELS[key]) return STRUCTURED_DATA_SECTION_LABELS[key];
  return key
    .replace(/_/g, ' ')
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function structuredValuePreviewLines(raw: unknown): StructuredPreviewLine[] {
  if (raw === null || raw === undefined) return [];
  if (typeof raw === 'object' && !Array.isArray(raw)) {
    return formatStructuredDataPreview(raw as Record<string, unknown>, 0, '');
  }
  if (Array.isArray(raw)) {
    if (raw.every((item) => typeof item === 'string' || typeof item === 'number')) {
      const joined = raw.map(String).join('、');
      return [
        {
          label: '内容',
          value: truncateExecutionPreviewValue(
            joined,
            EXECUTION_RESULT_LIMITS.maxArrayJoinChars
          )
        }
      ];
    }
    return [{ label: '内容', value: `共 ${raw.length} 项` }];
  }
  return [{ label: '内容', value: truncateExecutionPreviewValue(String(raw)) }];
}

function capSectionLines(
  lines: StructuredPreviewLine[],
  maxLines: number
): { lines: StructuredPreviewLine[]; truncated: boolean } {
  const cappedValues = lines.map((line) => ({
    ...line,
    value: truncateExecutionPreviewValue(line.value)
  }));
  if (cappedValues.length <= maxLines) {
    return { lines: cappedValues, truncated: false };
  }
  const kept = cappedValues.slice(0, maxLines);
  kept.push({
    label: '…',
    value: `另有 ${cappedValues.length - maxLines} 个字段未展示`
  });
  return { lines: kept, truncated: true };
}

export function buildStructuredDataSections(
  data: Record<string, unknown> | undefined
): StructuredDataSectionsResult {
  if (!data) return { sections: [], truncated: false };
  const sections: StructuredDataSection[] = [];
  let truncated = false;
  const entries = Object.entries(data);
  const maxSections = EXECUTION_RESULT_LIMITS.maxSections;

  for (let i = 0; i < entries.length; i += 1) {
    if (sections.length >= maxSections) {
      truncated = true;
      break;
    }
    const [key, raw] = entries[i];
    const rawLines = structuredValuePreviewLines(raw);
    if (!rawLines.length) continue;
    const { lines, truncated: linesTruncated } = capSectionLines(
      rawLines,
      EXECUTION_RESULT_LIMITS.maxLinesPerSection
    );
    if (linesTruncated) truncated = true;
    sections.push({
      key,
      title: structuredDataSectionTitle(key),
      lines
    });
  }

  if (entries.length > maxSections) {
    truncated = true;
    const omitted = entries.length - maxSections;
    sections.push({
      key: '__truncated_sections__',
      title: '…',
      lines: [{ label: '说明', value: `另有 ${omitted} 个结果区块未展示` }]
    });
  }

  return { sections, truncated };
}

export function hasStructuredDataToShow(
  payload: DeAgentResultPayload | Record<string, unknown> | undefined
): boolean {
  const protocol = asAgentResultPayload(payload);
  return buildStructuredDataSections(protocol?.structuredData).sections.length > 0;
}

/** Hoist legacy top-level node outputs into structuredData for display. */
export function normalizeAgentResultPayload(
  payload: DeAgentResultPayload | Record<string, unknown> | undefined
): DeAgentResultPayload | undefined {
  if (!payload || typeof payload !== 'object') return undefined;
  const raw = payload as Record<string, unknown>;
  const structured: Record<string, unknown> = {
    ...((raw.structuredData as Record<string, unknown> | undefined) ??
      (raw.structured_data as Record<string, unknown> | undefined) ??
      (raw.data as Record<string, unknown> | undefined) ??
      {})
  };
  for (const key of AGENT_STRUCTURED_OUTPUT_KEYS) {
    if (key in raw && !(key in structured)) {
      structured[key] = raw[key];
    }
  }
  return {
    ...(payload as DeAgentResultPayload),
    structuredData: Object.keys(structured).length
      ? structured
      : (raw.structuredData as Record<string, unknown> | undefined)
  };
}

export function asAgentResultPayload(
  payload: DeAgentResultPayload | Record<string, unknown> | undefined
): DeAgentResultPayload | undefined {
  return normalizeAgentResultPayload(payload);
}

export function sendFileItemsForMessage(
  message: DeMessageAgent,
  files: DeFileItem[]
): DeFileItem[] {
  if (message.executionPhase === 'converter') return [];
  const toolParts =
    message.streamParts?.filter((part) => part.toolName === 'send_file_to_user') ?? [];
  if (!toolParts.length) {
    if (message.executionPhase === 'worker' && message.nodeId) {
      return artifactFilesForNode(files, message.nodeId);
    }
    return [];
  }

  const names = new Set(collectSendFileNamesFromStreamParts(message.streamParts));

  return files.filter((file) => {
    if (file.source !== 'artifact') return false;
    if (!names.size) return true;
    if (names.has(file.name)) return true;
    if (message.nodeId && file.objectKey?.includes(`/${message.nodeId}/`)) return true;
    return false;
  });
}

export function handoffNotes(handoff: DePendingHumanAction['handoff']): string | undefined {
  if (!handoff || typeof handoff !== 'object') return undefined;
  const notes = (handoff as { notes?: string }).notes;
  return typeof notes === 'string' && notes.trim() ? notes.trim() : undefined;
}

export function findAgentMessageForStep(
  messages: DeMessage[],
  step: DeWorkflowStep | null | undefined
): DeMessageAgent | undefined {
  if (!step) return undefined;
  if (step.messageId) {
    const byId = messages.find(
      (m): m is DeMessageAgent => m.kind === 'agent' && m.id === step.messageId
    );
    if (byId) return byId;
  }
  if (!step.nodeId) return undefined;
  const candidates = messages.filter(
    (m): m is DeMessageAgent => m.kind === 'agent' && m.nodeId === step.nodeId
  );
  const converterMsgs = candidates.filter(
    (m) => m.executionPhase === 'converter' || m.id.endsWith('-converter')
  );
  if (converterMsgs.length) return converterMsgs[converterMsgs.length - 1];
  return candidates[candidates.length - 1];
}

export function artifactFilesForNode(files: DeFileItem[], nodeId?: string): DeFileItem[] {
  if (!nodeId) return files.filter((f) => f.source === 'artifact');
  return files.filter((f) => f.source === 'artifact' && f.objectKey?.includes(`/${nodeId}/`));
}

export function workflowStatusTone(statusLabel?: string): 'pending' | 'blocked' | 'failed' | 'default' {
  if (!statusLabel) return 'default';
  if (statusLabel.includes('待用户')) return 'pending';
  if (statusLabel.includes('受阻')) return 'blocked';
  if (statusLabel.includes('失败')) return 'failed';
  return 'default';
}

export function normalizeAvailableActions(
  actions?: DeAvailableAction[] | string[]
): DeAvailableAction[] {
  if (!actions?.length) return ['resolve'];
  return actions as DeAvailableAction[];
}

export function composerHintForHumanAction(action: DePendingHumanAction | undefined): string {
  if (!action) {
    return '正在等待用户补充。请上传所需文件，或在对话中说明处理结果后发送，系统会作为引导发送给当前节点 Agent 并继续处理。';
  }
  if (action.source === 'requires_human_review') {
    return '请确认该节点结果后继续：在输入框说明处理意见或补充材料后发送，或按下方操作引导处理。';
  }
  if (action.status === 'BLOCKED') {
    return '当前节点执行受阻，请检查配置、权限或外部依赖后，按下方引导补充信息或终止后重新规划。';
  }
  if (action.source === 'protocol_parse_failed') {
    return '本节点输出未能被系统识别为有效结果。请补充说明后重试本节点，或终止后重新规划。可直接发送以按原任务重试。';
  }
  if (action.status === 'FAILED') {
    return '当前节点执行失败。可补充说明后重试，或终止当前执行后重新规划流程。';
  }
  return '正在等待用户补充。请上传所需文件，或在对话中说明处理结果后发送，系统会作为引导发送给当前节点 Agent 并继续处理。';
}
