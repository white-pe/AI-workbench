import type {
  DeNotificationItem,
  DeEventSummary,
  DeFileItem,
  DeMessage,
  DePendingHumanAction,
  DeRiskAssessment,
  DeScreenshotAccessEntry,
  DeStreamPart,
  DeWorkflowStep
} from '@/types/workbench';

export type RealtimeEventType =
  | 'message.created'
  | 'message.stream.started'
  | 'message.stream.delta'
  | 'message.stream.completed'
  | 'message.stream.failed'
  | 'workflow.updated'
  | 'event.updated'
  | 'files.updated'
  | 'file.ingesting'
  | 'file.ingested'
  | 'file.ingest_failed'
  | 'screenshot.access.updated'
  | 'pending_actions.updated'
  | 'notification.created'
  | 'risk_assessment.created'
  | 'pong';

/** @deprecated use RealtimeEventType */
export type WsEventType = RealtimeEventType;

export interface RealtimeEnvelope<T = unknown> {
  type: RealtimeEventType;
  payload: T;
}

/** @deprecated use RealtimeEnvelope */
export type WsEnvelope<T = unknown> = RealtimeEnvelope<T>;

export interface StreamStartedPayload {
  eventId: string;
  messageId: string;
  nodeId?: string;
  agentId?: string;
  actorName: string;
  actorType: 'manager' | 'agent';
  message: DeMessage;
}

export interface StreamDeltaPayload {
  eventId: string;
  messageId: string;
  nodeId?: string;
  agentId?: string;
  actorName: string;
  actorType: 'manager' | 'agent';
  part: DeStreamPart;
  summary?: string;
  statusLabel?: string;
}

export interface StreamCompletedPayload {
  eventId: string;
  messageId: string;
  finalSummary: string;
  status: 'running' | 'done' | 'pending';
  statusLabel: string;
  message?: DeMessage;
  pendingHumanActions?: DePendingHumanAction[];
}

export interface PendingActionsUpdatedPayload {
  eventId: string;
  pendingHumanActions: DePendingHumanAction[];
}

export interface FileIngestPayload {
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

export interface ScreenshotAccessUpdatedPayload {
  entries: DeScreenshotAccessEntry[];
}

export interface EventStreamHandlers {
  onMessage?: (msg: DeMessage) => void;
  onStreamStarted?: (payload: StreamStartedPayload) => void;
  onStreamDelta?: (payload: StreamDeltaPayload) => void;
  onStreamCompleted?: (payload: StreamCompletedPayload) => void;
  onWorkflow?: (steps: DeWorkflowStep[]) => void;
  onEvent?: (summary: Partial<DeEventSummary>) => void;
  onFiles?: (files: DeFileItem[]) => void;
  onFileIngesting?: (payload: FileIngestPayload) => void;
  onFileIngested?: (payload: FileIngestPayload) => void;
  onFileIngestFailed?: (payload: FileIngestPayload) => void;
  onScreenshotAccessUpdated?: (payload: ScreenshotAccessUpdatedPayload) => void;
  onPendingActions?: (payload: PendingActionsUpdatedPayload) => void;
  onRiskAssessment?: (assessment: DeRiskAssessment) => void;
}

export interface UserNotificationStreamHandlers {
  onNotification?: (item: DeNotificationItem) => void;
}

export interface EventStreamOptions {
  signal?: AbortSignal;
  /** Called after a connection error, before the next reconnect attempt succeeds. */
  onReconnectAfterError?: () => void;
}

export interface UserNotificationStreamOptions {
  signal?: AbortSignal;
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '/api/v1').replace(/\/$/, '');

const MIN_BACKOFF_MS = 1000;
const MAX_BACKOFF_MS = 30000;

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException('Aborted', 'AbortError'));
      return;
    }
    const timer = window.setTimeout(resolve, ms);
    signal?.addEventListener(
      'abort',
      () => {
        window.clearTimeout(timer);
        reject(new DOMException('Aborted', 'AbortError'));
      },
      { once: true }
    );
  });
}

function dispatchEventEnvelope(handlers: EventStreamHandlers, data: RealtimeEnvelope) {
  if (data.type === 'message.created') {
    handlers.onMessage?.(data.payload as DeMessage);
  } else if (data.type === 'message.stream.started') {
    handlers.onStreamStarted?.(data.payload as StreamStartedPayload);
  } else if (data.type === 'message.stream.delta') {
    handlers.onStreamDelta?.(data.payload as StreamDeltaPayload);
  } else if (data.type === 'message.stream.completed' || data.type === 'message.stream.failed') {
    handlers.onStreamCompleted?.(data.payload as StreamCompletedPayload);
  } else if (data.type === 'workflow.updated') {
    handlers.onWorkflow?.(data.payload as DeWorkflowStep[]);
  } else if (data.type === 'event.updated') {
    handlers.onEvent?.(data.payload as Partial<DeEventSummary>);
  } else if (data.type === 'files.updated') {
    handlers.onFiles?.(data.payload as DeFileItem[]);
  } else if (data.type === 'file.ingesting') {
    handlers.onFileIngesting?.(data.payload as FileIngestPayload);
  } else if (data.type === 'file.ingested') {
    handlers.onFileIngested?.(data.payload as FileIngestPayload);
  } else if (data.type === 'file.ingest_failed') {
    handlers.onFileIngestFailed?.(data.payload as FileIngestPayload);
  } else if (data.type === 'screenshot.access.updated') {
    handlers.onScreenshotAccessUpdated?.(data.payload as ScreenshotAccessUpdatedPayload);
  } else if (data.type === 'pending_actions.updated') {
    handlers.onPendingActions?.(data.payload as PendingActionsUpdatedPayload);
  } else if (data.type === 'risk_assessment.created') {
    handlers.onRiskAssessment?.(data.payload as DeRiskAssessment);
  }
}

/** Locate the next SSE event boundary (sse-starlette uses CRLF). */
export function findSseEventSeparator(buffer: string): { index: number; length: number } | null {
  const crlf = buffer.indexOf('\r\n\r\n');
  const lf = buffer.indexOf('\n\n');
  if (crlf >= 0 && (lf < 0 || crlf <= lf)) {
    return { index: crlf, length: 4 };
  }
  if (lf >= 0) {
    return { index: lf, length: 2 };
  }
  return null;
}

/** Parse one SSE event block into a realtime envelope (ignores comment-only blocks). */
export function parseSseEventBlock(block: string): RealtimeEnvelope | null {
  for (const rawLine of block.split(/\r\n|\n|\r/)) {
    const line = rawLine.replace(/\r$/, '').trim();
    if (!line.startsWith('data:')) continue;
    const payload = line.slice(5).trim();
    if (!payload) continue;
    return JSON.parse(payload) as RealtimeEnvelope;
  }
  return null;
}

/** Drain complete SSE events from a growing text buffer. */
export function drainSseBuffer(
  buffer: string,
  onData: (data: RealtimeEnvelope) => void
): string {
  let rest = buffer;
  while (true) {
    const sep = findSseEventSeparator(rest);
    if (!sep) break;
    const block = rest.slice(0, sep.index);
    rest = rest.slice(sep.index + sep.length);
    try {
      const envelope = parseSseEventBlock(block);
      if (envelope) {
        onData(envelope);
      }
    } catch {
      /* ignore malformed SSE blocks */
    }
  }
  return rest;
}

async function readSseLoop(
  response: Response,
  onData: (data: RealtimeEnvelope) => void,
  signal?: AbortSignal
): Promise<void> {
  if (!response.body) {
    throw new Error('SSE response has no body');
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    while (true) {
      if (signal?.aborted) {
        await reader.cancel();
        return;
      }
      const { done, value } = await reader.read();
      if (done) {
        buffer += decoder.decode();
        buffer = drainSseBuffer(buffer, onData);
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      buffer = drainSseBuffer(buffer, onData);
    }
  } finally {
    reader.releaseLock();
  }
}

async function openEventSource(
  url: string,
  signal: AbortSignal | undefined,
  onData: (data: RealtimeEnvelope) => void
): Promise<'closed' | 'error'> {
  const { buildAuthHeaders } = await import('@/utils/authHeaders');
  const { handleUnauthorized } = await import('@/utils/handleUnauthorized');
  const response = await fetch(url, {
    method: 'GET',
    headers: {
      Accept: 'text/event-stream',
      ...buildAuthHeaders()
    },
    signal
  });
  if (response.status === 401) {
    await handleUnauthorized();
    throw new Error('SSE unauthorized');
  }
  if (!response.ok) {
    throw new Error(`SSE failed: ${response.status}`);
  }
  try {
    await readSseLoop(response, onData, signal);
    return 'closed';
  } catch (err) {
    if (signal?.aborted) return 'closed';
    throw err;
  }
}

export async function connectEventStream(
  eventId: string,
  handlers: EventStreamHandlers,
  options?: EventStreamOptions
): Promise<void> {
  const url = `${API_BASE}/events/${encodeURIComponent(eventId)}/stream`;
  let backoff = MIN_BACKOFF_MS;
  let pendingRefresh = false;

  while (!options?.signal?.aborted) {
    try {
      if (pendingRefresh) {
        options?.onReconnectAfterError?.();
        pendingRefresh = false;
      }
      const status = await openEventSource(url, options?.signal, (data) => {
        dispatchEventEnvelope(handlers, data);
      });
      if (options?.signal?.aborted) return;
      if (status === 'closed') {
        pendingRefresh = true;
        try {
          await sleep(backoff, options?.signal);
        } catch {
          return;
        }
        backoff = Math.min(backoff * 2, MAX_BACKOFF_MS);
        continue;
      }
      backoff = MIN_BACKOFF_MS;
    } catch {
      if (options?.signal?.aborted) return;
      pendingRefresh = true;
      try {
        await sleep(backoff, options?.signal);
      } catch {
        return;
      }
      backoff = Math.min(backoff * 2, MAX_BACKOFF_MS);
    }
  }
}

export async function connectUserNotificationStream(
  handlers: UserNotificationStreamHandlers,
  options?: UserNotificationStreamOptions
): Promise<void> {
  const url = `${API_BASE}/users/me/notifications/stream`;
  let backoff = MIN_BACKOFF_MS;

  while (!options?.signal?.aborted) {
    try {
      const status = await openEventSource(url, options?.signal, (data) => {
        if (data.type === 'notification.created') {
          handlers.onNotification?.(data.payload as DeNotificationItem);
        }
      });
      if (options?.signal?.aborted) return;
      if (status === 'closed') {
        try {
          await sleep(backoff, options?.signal);
        } catch {
          return;
        }
        backoff = Math.min(backoff * 2, MAX_BACKOFF_MS);
        continue;
      }
      backoff = MIN_BACKOFF_MS;
    } catch {
      if (options?.signal?.aborted) return;
      try {
        await sleep(backoff, options?.signal);
      } catch {
        return;
      }
      backoff = Math.min(backoff * 2, MAX_BACKOFF_MS);
    }
  }
}

export function parseRealtimeEnvelope(raw: string): RealtimeEnvelope | null {
  try {
    return JSON.parse(raw) as RealtimeEnvelope;
  } catch {
    return null;
  }
}
