import { ElMessage } from 'element-plus';
import { defineStore } from 'pinia';
import { computed, ref, watch } from 'vue';
import * as eventsApi from '@/api/events';
import * as filesApi from '@/api/files';
import { connectEventStream } from '@/api/sse';
import type { RealtimeEventType } from '@/api/sse';
import { useEventFolderStore } from '@/store/eventFolders';
import { applyAgentStreamEvent } from '@/utils/agentStreamReducer';
import {
  isEventCompleted
} from '@/utils/eventLifecycle';
import { mergeMentionsForSend } from '@/utils/messageMentions';
import { validateMentionsLocally } from '@/utils/mentionTargets';
import { ApiError } from '@/api/client';
import { sortEventsByRecent } from '@/utils/eventListSort';
import {
  isAgentActivelyExecuting,
  needsDetailRefreshFromStream,
  resolveActivePlanMessageId
} from '@/utils/workbenchDisplay';
import type { PendingActionsUpdatedPayload, StreamCompletedPayload, FileIngestPayload, StreamDeltaPayload } from '@/api/sse';
import type {
  ComposerAttachment,
  DeEventDetail,
  DeEventSummary,
  DeFileItem,
  DeMember,
  DeMessage,
  DeMessageAgent,
  DeMessageMention,
  DeRiskAssessment,
  DeRiskMonitorMode,
  DeSendFileIngestState,
  DeHumanActionResolvePayload,
  DeHumanActionResolveResponse,
  DeUserMessageDelivery
} from '@/types/workbench';
import {
  applyFileIngestedToDetail,
  hydrateScreenshotAccessMap,
  ingestStateFromPayload,
  isBrowserScreenshotArtifactRef,
  mergeDeliveredScreenshotFilesFromMessages,
  pruneDoneIngestStatesForEvent,
  resolveSendFileIngestKey,
  upsertScreenshotAccessMap,
  workspacePathFromArtifactRef
} from '@/utils/sendFileIngest';
import { sendFileArtifactHintsFromToolParts } from '@/utils/sendFileArtifacts';

const GUIDE_DRAFT_KEY = 'linli.guideDraftEventId';

export interface SubmitTaskFromGuidePayload {
  managerId: string;
  agentIds: string[];
  description: string;
  dataSourceId?: string;
  participantUserIds?: number[];
  riskMonitorMode?: DeRiskMonitorMode;
  autoProceedEnabled?: boolean;
}

function readGuideDraftEventId(): string | null {
  if (typeof sessionStorage === 'undefined') return null;
  return sessionStorage.getItem(GUIDE_DRAFT_KEY);
}

function writeGuideDraftEventId(eventId: string) {
  sessionStorage.setItem(GUIDE_DRAFT_KEY, eventId);
}

function clearGuideDraftEventId() {
  if (typeof sessionStorage === 'undefined') return;
  sessionStorage.removeItem(GUIDE_DRAFT_KEY);
}

function fileItemToComposerAttachment(item: DeFileItem): ComposerAttachment {
  return {
    localKey: item.id,
    fileName: item.name,
    size: item.size,
    status: 'done',
    progress: 100,
    fileId: item.id
  };
}

function truncateTitle(text: string, max = 24): string {
  const t = text.trim();
  if (!t) return '';
  return t.length <= max ? t : `${t.slice(0, max)}…`;
}

export function buildComposerMessageText(description: string): string {
  return description.trim();
}

function emptyDetail(): DeEventDetail {
  return { members: [], workflow: [], files: [], messages: [] };
}

function cloneDetail(detail: DeEventDetail): DeEventDetail {
  return {
    ...detail,
    messages: [...detail.messages],
    members: [...detail.members],
    workflow: [...detail.workflow],
    workflowEdges: detail.workflowEdges ? [...detail.workflowEdges] : undefined,
    files: [...detail.files],
    pendingHumanActions: [...(detail.pendingHumanActions ?? [])],
    riskAssessments: [...(detail.riskAssessments ?? [])]
  };
}

export const useWorkbenchEventStore = defineStore('workbenchEvent', () => {
  const folderStore = useEventFolderStore();
  const events = ref<DeEventSummary[]>([]);
  const currentEventId = ref('');
  const detailsByEventId = ref<Record<string, DeEventDetail>>({});
  const sendFileIngestByRef = ref<Record<string, DeSendFileIngestState>>({});
  const screenshotAccessByPath = ref<Record<string, import('@/types/workbench').DeScreenshotAccessState>>({});
  const screenshotIngestFailedPaths = ref<Set<string>>(new Set());
  const loading = ref(false);
  const apiReady = ref(false);
  const lastUserMessageDelivery = ref<DeUserMessageDelivery | null>(null);
  const cancelling = ref(false);
  const scrollToMessageId = ref<string | null>(null);
  let streamAbort: AbortController | null = null;
  let streamConnectedEventId: string | null = null;
  function getOrCreateDetail(eventId: string): DeEventDetail {
    if (!detailsByEventId.value[eventId]) {
      detailsByEventId.value[eventId] = emptyDetail();
    }
    return detailsByEventId.value[eventId];
  }

  const currentEvent = computed(() => {
    if (!currentEventId.value) return undefined;
    return events.value.find((e) => e.id === currentEventId.value);
  });

  const currentDetail = computed(() => {
    const id = currentEventId.value;
    if (!id) return emptyDetail();
    const cached = detailsByEventId.value[id];
    if (cached) return cached;
    return emptyDetail();
  });

  const currentMessages = computed(() => currentDetail.value.messages);

  const uncategorizedEvents = computed(() =>
    events.value.filter((e) => !folderStore.eventIdToFolderId[e.id])
  );

  const eventsInProgress = computed(() =>
    sortEventsByRecent(uncategorizedEvents.value.filter((e) => !isEventCompleted(e)))
  );

  const eventsCompleted = computed(() =>
    sortEventsByRecent(uncategorizedEvents.value.filter((e) => isEventCompleted(e)))
  );

  function eventsInFolder(folderId: string) {
    return sortEventsByRecent(
      events.value.filter((e) => folderStore.eventIdToFolderId[e.id] === folderId)
    );
  }

  const activePlanMessageId = computed(
    () => currentDetail.value?.planningMessageId ?? null
  );

  const canConfirmPlanning = computed(
    () => currentEvent.value?.lifecycle === 'awaiting_confirmation'
  );

  const canAcceptEvent = computed(() => {
    const lifecycle = currentEvent.value?.lifecycle;
    return (
      currentEvent.value?.status === 'in_progress' &&
      (lifecycle === 'awaiting_acceptance' || Boolean(currentEvent.value?.acceptanceEligible))
    );
  });

  const acceptingEvent = ref(false);

  const isAgentExecuting = computed(() =>
    isAgentActivelyExecuting(currentDetail.value, currentEvent.value?.lifecycle)
  );

  function patchEventSummary(id: string, patch: Partial<DeEventSummary>) {
    const idx = events.value.findIndex((e) => e.id === id);
    if (idx >= 0) {
      events.value[idx] = { ...events.value[idx], ...patch };
    }
  }

  function upsertMessage(eventId: string, msg: DeMessage) {
    const detail = getOrCreateDetail(eventId);
    const i = detail.messages.findIndex((m) => m.id === msg.id);
    if (i >= 0) {
      detail.messages[i] = msg;
    } else {
      detail.messages = [...detail.messages, msg];
    }
  }

  function applyAgentStream(eventId: string, type: RealtimeEventType, payload: unknown) {
    const detail = getOrCreateDetail(eventId);
    applyAgentStreamEvent(detail, type, payload);
    // Force reactive refresh after in-place stream part mutations.
    detail.messages = [...detail.messages];
  }

  /** Keep detail.planningMessageId in sync when WS completes before GET detail is refetched. */
  function syncPlanningMessageId(eventId: string) {
    const detail = getOrCreateDetail(eventId);
    const resolved = resolveActivePlanMessageId(detail.messages, detail.planningMessageId);
    if (resolved) {
      detail.planningMessageId = resolved;
    }
  }

  function requestScrollToMessage(messageId: string) {
    scrollToMessageId.value = messageId;
  }

  function consumeScrollToMessageId(): string | null {
    const id = scrollToMessageId.value;
    scrollToMessageId.value = null;
    return id;
  }

  function applyPendingHumanActions(eventId: string, actions: PendingActionsUpdatedPayload['pendingHumanActions']) {
    const detail = getOrCreateDetail(eventId);
    detail.pendingHumanActions = [...actions];
  }

  function applyRiskAssessment(eventId: string, assessment: DeRiskAssessment) {
    const detail = getOrCreateDetail(eventId);
    const assessments = [...(detail.riskAssessments ?? [])];
    const index = assessments.findIndex((item) => item.id === assessment.id);
    if (index >= 0) {
      assessments[index] = assessment;
    } else {
      assessments.push(assessment);
    }
    detail.riskAssessments = assessments;
  }

  function upsertSendFileIngestState(state: DeSendFileIngestState) {
    const key = resolveSendFileIngestKey(
      state.eventId,
      state.messageId,
      state.artifactRef,
      state.name
    );
    sendFileIngestByRef.value = {
      ...sendFileIngestByRef.value,
      [key]: state
    };
  }

  function markScreenshotIngestFailed(path: string) {
    if (!path) return;
    screenshotIngestFailedPaths.value = new Set([...screenshotIngestFailedPaths.value, path]);
  }

  function clearScreenshotIngestFailed(path: string) {
    if (!path || !screenshotIngestFailedPaths.value.has(path)) return;
    const next = new Set(screenshotIngestFailedPaths.value);
    next.delete(path);
    screenshotIngestFailedPaths.value = next;
  }

  function applyFileIngesting(payload: FileIngestPayload) {
    upsertSendFileIngestState({
      ...ingestStateFromPayload(payload),
      status: 'loading'
    });
  }

  function applyScreenshotAccessUpdated(entries: import('@/types/workbench').DeScreenshotAccessEntry[]) {
    if (!entries.length) return;
    let next = screenshotAccessByPath.value;
    for (const entry of entries) {
      next = upsertScreenshotAccessMap(next, entry);
      clearScreenshotIngestFailed(entry.path);
    }
    screenshotAccessByPath.value = next;
  }

  function applyFileIngested(payload: FileIngestPayload) {
    const detail = getOrCreateDetail(payload.eventId);
    const result = applyFileIngestedToDetail(detail.files, payload);
    if (!result) return;
    if (result.screenshotAccess) {
      screenshotAccessByPath.value = upsertScreenshotAccessMap(
        screenshotAccessByPath.value,
        result.screenshotAccess
      );
      clearScreenshotIngestFailed(result.screenshotAccess.path);
    }
    if (result.mergedIntoDetail) {
      detail.files = result.files;
      sendFileIngestByRef.value = pruneDoneIngestStatesForEvent(
        sendFileIngestByRef.value,
        payload.eventId,
        detail.files
      );
    }
    upsertSendFileIngestState({
      ...ingestStateFromPayload(payload),
      status: 'done',
      accessUrl: payload.file?.accessUrl ?? payload.accessUrl,
      file: payload.file
    });
  }

  function applyFileIngestFailed(payload: FileIngestPayload) {
    upsertSendFileIngestState({
      ...ingestStateFromPayload(payload),
      status: 'failed',
      errorCode: payload.errorCode
    });
    if (isBrowserScreenshotArtifactRef(payload.artifactRef)) {
      const path = workspacePathFromArtifactRef(payload.artifactRef);
      if (path) markScreenshotIngestFailed(path);
    }
  }

  function applyOptimisticSendFileLoading(eventId: string, payload: StreamDeltaPayload) {
    const part = payload.part;
    if (part.toolName !== 'send_file_to_user' || part.type !== 'tool_result' || part.status !== 'done') {
      return;
    }
    const toolCallPart = getOrCreateDetail(eventId)
      .messages.filter((m): m is DeMessageAgent => m.kind === 'agent' && m.id === payload.messageId)
      .flatMap((m) => m.streamParts ?? [])
      .find((p) => p.type === 'tool_call' && p.toolCallId && p.toolCallId === part.toolCallId);
    for (const hint of sendFileArtifactHintsFromToolParts(toolCallPart, part)) {
      const key = resolveSendFileIngestKey(
        eventId,
        payload.messageId,
        hint.artifactRef,
        hint.name
      );
      const detail = getOrCreateDetail(eventId);
      const alreadyFile = detail.files.some(
        (file) =>
          (hint.artifactRef && file.artifactRef === hint.artifactRef) ||
          (file.source === 'artifact' && file.name === hint.name)
      );
      if (alreadyFile) continue;
      const existing = sendFileIngestByRef.value[key];
      if (existing?.status === 'done' || existing?.status === 'failed') continue;
      upsertSendFileIngestState({
        status: 'loading',
        eventId,
        messageId: payload.messageId,
        artifactRef: hint.artifactRef ?? key,
        name: hint.name,
        toolCallId: part.toolCallId,
        partId: part.id
      });
    }
  }

  function disconnectStream() {
    streamAbort?.abort();
    streamAbort = null;
    streamConnectedEventId = null;
  }

  function connectStream(eventId: string) {
    if (!eventId?.trim()) {
      disconnectStream();
      return;
    }
    if (streamConnectedEventId === eventId && streamAbort && !streamAbort.signal.aborted) {
      return;
    }
    disconnectStream();
    streamConnectedEventId = eventId;
    streamAbort = new AbortController();
    const signal = streamAbort.signal;
    void connectEventStream(
      eventId,
      {
        onMessage: (msg) => upsertMessage(eventId, msg),
        onStreamStarted: (payload) => applyAgentStream(eventId, 'message.stream.started', payload),
        onStreamDelta: (payload) => {
          applyAgentStream(eventId, 'message.stream.delta', payload);
          applyOptimisticSendFileLoading(eventId, payload);
        },
        onStreamCompleted: (payload) => {
          applyAgentStream(eventId, 'message.stream.completed', payload);
          syncPlanningMessageId(eventId);
          const p = payload as StreamCompletedPayload;
          if (p.pendingHumanActions) {
            applyPendingHumanActions(eventId, p.pendingHumanActions);
          } else if (needsDetailRefreshFromStream(p.status, p.statusLabel)) {
            void fetchEventDetail(eventId);
          }
        },
        onPendingActions: (payload) => applyPendingHumanActions(eventId, payload.pendingHumanActions),
        onRiskAssessment: (assessment) => applyRiskAssessment(eventId, assessment),
        onWorkflow: (steps) => {
          const detail = getOrCreateDetail(eventId);
          detail.workflow = steps;
          if (currentEvent.value?.lifecycle === 'awaiting_confirmation') {
            syncPlanningMessageId(eventId);
          }
        },
        onEvent: (patch) => {
          patchEventSummary(eventId, patch);
          if (patch.lifecycle === 'awaiting_confirmation') {
            syncPlanningMessageId(eventId);
          }
          if (patch.lifecycle === 'awaiting_acceptance' || patch.acceptanceEligible) {
            void fetchEventDetail(eventId);
          }
        },
        onFiles: (files) => {
          const detail = getOrCreateDetail(eventId);
          detail.files = files;
          sendFileIngestByRef.value = pruneDoneIngestStatesForEvent(
            sendFileIngestByRef.value,
            eventId,
            files
          );
        },
        onFileIngesting: (payload) => applyFileIngesting(payload),
        onFileIngested: (payload) => applyFileIngested(payload),
        onFileIngestFailed: (payload) => applyFileIngestFailed(payload),
        onScreenshotAccessUpdated: (payload) => applyScreenshotAccessUpdated(payload.entries)
      },
      {
        signal,
        onReconnectAfterError: () => {
          void fetchEventDetail(eventId);
        }
      }
    );
  }

  async function loadEvents() {
    try {
      events.value = await eventsApi.listEvents();
      apiReady.value = true;
      if (events.value.length === 0) {
        currentEventId.value = '';
        return;
      }
      const activeId = currentEventId.value.trim();
      if (activeId && !events.value.some((e) => e.id === activeId)) {
        currentEventId.value = events.value[0]?.id ?? '';
      }
    } catch (e) {
      console.warn('加载事件列表失败', e);
      events.value = [];
      currentEventId.value = '';
    }
  }

  async function fetchEventDetail(eventId: string) {
    loading.value = true;
    try {
      const [core, messages, workflow, files, stagedFiles, screenshotAccess] = await Promise.all([
        eventsApi.getEventCore(eventId),
        eventsApi.getEventMessages(eventId),
        eventsApi.getEventWorkflow(eventId),
        filesApi.listFiles(eventId),
        filesApi.listStagedFiles(eventId),
        filesApi.listScreenshotAccess(eventId)
      ]);
      const mergedFiles = mergeDeliveredScreenshotFilesFromMessages(files, messages, screenshotAccess);
      const detail: DeEventDetail = {
        ...core,
        messages,
        workflow: workflow.workflow,
        workflowEdges: workflow.workflowEdges,
        files: mergedFiles,
        stagedFiles,
        riskAssessments: []
      };
      detailsByEventId.value[eventId] = cloneDetail(detail);
      screenshotAccessByPath.value = hydrateScreenshotAccessMap({}, screenshotAccess);
      screenshotIngestFailedPaths.value = new Set();
      apiReady.value = true;
    } catch (e) {
      console.warn(`加载事件 ${eventId} 失败`, e);
      delete detailsByEventId.value[eventId];
      throw e;
    } finally {
      loading.value = false;
    }
  }

  async function setCurrentEventId(id: string) {
    currentEventId.value = id;
    screenshotAccessByPath.value = {};
    screenshotIngestFailedPaths.value = new Set();
    if (!id) return;
    await fetchEventDetail(id);
  }

  async function cancelExecution() {
    const eventId = currentEventId.value;
    cancelling.value = true;
    try {
      await eventsApi.cancelExecution(eventId);
    } finally {
      cancelling.value = false;
    }
  }

  async function uploadFiles(eventId: string, files: File[]): Promise<DeFileItem[]> {
    if (!files.length) return [];

    const uploaded = await Promise.all(files.map((file) => filesApi.uploadFile(eventId, file)));
    const detail = getOrCreateDetail(eventId);
    const existingIds = new Set(detail.files.map((file) => file.id));
    detail.files = [...detail.files, ...uploaded.filter((file) => !existingIds.has(file.id))];
    return uploaded;
  }

  async function uploadStagedFile(
    eventId: string,
    file: File,
    onProgress?: (percent: number) => void
  ): Promise<DeFileItem> {
    return filesApi.uploadStagedFile(eventId, file, onProgress);
  }

  async function commitStagedFiles(eventId: string, fileIds: string[]): Promise<DeFileItem[]> {
    if (!fileIds.length) return [];

    const committed = await filesApi.commitStagedFiles(eventId, fileIds);
    const detail = getOrCreateDetail(eventId);
    const existingIds = new Set(detail.files.map((file) => file.id));
    detail.files = [...detail.files, ...committed.filter((file) => !existingIds.has(file.id))];
    return committed;
  }

  async function deleteStagedFile(eventId: string, fileId: string): Promise<void> {
    await filesApi.deleteStagedFile(eventId, fileId);
  }

  async function ensureGuideDraftEvent(): Promise<string> {
    const existing = readGuideDraftEventId();
    if (existing) {
      try {
        await eventsApi.getEventCore(existing);
        return existing;
      } catch {
        clearGuideDraftEventId();
      }
    }

    const draft = await eventsApi.createGuideDraftEvent();
    writeGuideDraftEventId(draft.id);
    return draft.id;
  }

  async function fetchGuideStagedAttachments(): Promise<ComposerAttachment[]> {
    const eventId = readGuideDraftEventId();
    if (!eventId) return [];

    try {
      const staged = await filesApi.listStagedFiles(eventId);
      return staged.map(fileItemToComposerAttachment);
    } catch {
      clearGuideDraftEventId();
      return [];
    }
  }

  async function uploadGuideAttachment(
    file: File,
    onProgress?: (percent: number) => void
  ): Promise<DeFileItem> {
    const eventId = await ensureGuideDraftEvent();
    return uploadStagedFile(eventId, file, onProgress);
  }

  async function removeGuideAttachment(fileId: string): Promise<void> {
    const eventId = readGuideDraftEventId();
    if (!eventId) return;
    await deleteStagedFile(eventId, fileId);
  }

  async function submitTaskFromGuide(payload: SubmitTaskFromGuidePayload): Promise<string> {
    const {
      managerId,
      agentIds,
      description,
      dataSourceId,
      participantUserIds = [],
      riskMonitorMode = 'strict',
      autoProceedEnabled = false
    } = payload;
    const eventId = await ensureGuideDraftEvent();
    const title = truncateTitle(description) || `新任务 ${events.value.length + 1}`;

    const submitPayload: {
      title: string;
      managerId: string;
      agentIds: string[];
      text: string;
      dataSourceId?: string;
      participantUserIds?: number[];
      riskMonitorMode?: DeRiskMonitorMode;
      autoProceedEnabled?: boolean;
    } = {
      title,
      managerId,
      agentIds,
      text: description.trim(),
      riskMonitorMode,
      autoProceedEnabled
    };
    if (dataSourceId) {
      submitPayload.dataSourceId = dataSourceId;
    }
    if (participantUserIds.length) {
      submitPayload.participantUserIds = participantUserIds;
    }
    const response = await eventsApi.submitGuide(eventId, submitPayload);

    events.value = [response.summary, ...events.value.filter((e) => e.id !== eventId)];
    upsertMessage(eventId, response.message);
    lastUserMessageDelivery.value = response.delivery;
    currentEventId.value = eventId;
    clearGuideDraftEventId();
    await fetchEventDetail(eventId);
    return eventId;
  }

  async function createDraftEvent(): Promise<string> {
    const draft = await eventsApi.createEvent({
      managerId: 'manager_generic',
      agentIds: ['agent_pm']
    });
    events.value = [draft, ...events.value];
    currentEventId.value = draft.id;
    await fetchEventDetail(draft.id);
    return draft.id;
  }

  async function deleteEvent(id: string): Promise<string | undefined> {
    await eventsApi.deleteEvent(id);

    events.value = events.value.filter((event) => event.id !== id);
    delete detailsByEventId.value[id];
    folderStore.removeEventFromFolders(id);

    const nextId = events.value[0]?.id;
    if (currentEventId.value === id) {
      disconnectStream();
      currentEventId.value = nextId ?? '';
    }

    return nextId;
  }

  const EVENT_TITLE_MAX = 80;

  async function renameEvent(eventId: string, title: string): Promise<boolean> {
    const normalized = title.trim();
    if (!normalized) {
      ElMessage.warning('标题不能为空');
      return false;
    }
    if (normalized.length > EVENT_TITLE_MAX) {
      ElMessage.warning(`标题不能超过 ${EVENT_TITLE_MAX} 个字符`);
      return false;
    }

    const prev = events.value.find((e) => e.id === eventId)?.title;
    patchEventSummary(eventId, { title: normalized });

    try {
      const summary = await eventsApi.patchEvent(eventId, { title: normalized });
      patchEventSummary(summary.id, summary);
      return true;
    } catch (error) {
      if (prev !== undefined) {
        patchEventSummary(eventId, { title: prev });
      }
      throw error;
    }
  }

  function resolveManagerMemberId(members: DeMember[]): string | undefined {
    return members.find(
      (m) => m.role === 'Manager' || m.tag?.toLowerCase() === 'manager' || m.role.includes('经理')
    )?.id;
  }

  async function appendUserMessage(
    text: string,
    explicitMentions: DeMessageMention[] = [],
    options?: { fileIds?: string[] }
  ): Promise<DeUserMessageDelivery | undefined> {
    const eventId = currentEventId.value;
    const trimmed = text.trim();
    const fileIds = (options?.fileIds ?? []).filter(Boolean);
    if (!trimmed && !fileIds.length) return;

    const detail = getOrCreateDetail(eventId);
    const mentions = mergeMentionsForSend(
      trimmed,
      detail.members,
      explicitMentions,
      resolveManagerMemberId(detail.members)
    );

    const validationError = validateMentionsLocally(mentions, detail.members);
    if (validationError) {
      throw new ApiError(validationError, 400);
    }

    const response = await eventsApi.sendMessage(eventId, {
      text: trimmed,
      mentions,
      fileIds: fileIds.length ? fileIds : undefined
    });
    upsertMessage(eventId, response.message);
    if (fileIds.length) {
      await fetchEventDetail(eventId);
    }
    lastUserMessageDelivery.value = response.delivery;
    return response.delivery;
  }

  async function resolvePendingHumanAction(
    actionId: string,
    payload: DeHumanActionResolvePayload
  ): Promise<DeHumanActionResolveResponse> {
    const eventId = currentEventId.value;
    if (!actionId) {
      throw new ApiError('待办缺少 id', 400);
    }

    const response = await eventsApi.resolveHumanAction(eventId, actionId, payload);
    lastUserMessageDelivery.value = response.delivery;
    await fetchEventDetail(eventId);
    return response;
  }

  async function confirmPlanning() {
    const eventId = currentEventId.value;
    const summary = await eventsApi.confirmPlanning(eventId);
    patchEventSummary(summary.id, summary);
  }

  async function acceptEvent() {
    const eventId = currentEventId.value;
    if (!eventId) return;
    acceptingEvent.value = true;
    try {
      const summary = await eventsApi.acceptEvent(eventId);
      patchEventSummary(summary.id, summary);
    } finally {
      acceptingEvent.value = false;
    }
  }

  watch([currentEventId, apiReady], ([id, ready]) => {
    if (!ready) return;
    if (!id?.trim()) {
      disconnectStream();
      return;
    }
    connectStream(id);
  });

  function reset() {
    disconnectStream();
    events.value = [];
    currentEventId.value = '';
    detailsByEventId.value = {};
    sendFileIngestByRef.value = {};
    screenshotAccessByPath.value = {};
    screenshotIngestFailedPaths.value = new Set();
    loading.value = false;
    apiReady.value = false;
    lastUserMessageDelivery.value = null;
    cancelling.value = false;
    scrollToMessageId.value = null;
    acceptingEvent.value = false;
    clearGuideDraftEventId();
  }

  return {
    events,
    currentEventId,
    currentEvent,
    currentDetail,
    currentMessages,
    uncategorizedEvents,
    eventsInProgress,
    eventsCompleted,
    eventsInFolder,
    activePlanMessageId,
    canConfirmPlanning,
    canAcceptEvent,
    acceptingEvent,
    isAgentExecuting,
    cancelling,
    loading,
    apiReady,
    lastUserMessageDelivery,
    sendFileIngestByRef,
    screenshotAccessByPath,
    screenshotIngestFailedPaths,
    setCurrentEventId,
    createDraftEvent,
    submitTaskFromGuide,
    ensureGuideDraftEvent,
    fetchGuideStagedAttachments,
    uploadGuideAttachment,
    removeGuideAttachment,
    deleteEvent,
    renameEvent,
    appendUserMessage,
    resolvePendingHumanAction,
    uploadFiles,
    uploadStagedFile,
    commitStagedFiles,
    deleteStagedFile,
    confirmPlanning,
    acceptEvent,
    cancelExecution,
    reset,
    loadEvents,
    fetchEventDetail,
    requestScrollToMessage,
    consumeScrollToMessageId
  };
});
