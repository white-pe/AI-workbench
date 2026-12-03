import type {
  StreamCompletedPayload,
  StreamDeltaPayload,
  StreamStartedPayload,
  RealtimeEventType
} from '@/api/sse';
import type { DeEventDetail, DeMessage, DeMessageAgent, DeStreamPart } from '@/types/workbench';

export type AgentStreamEnvelope =
  | { type: 'message.stream.started'; payload: StreamStartedPayload }
  | { type: 'message.stream.delta'; payload: StreamDeltaPayload }
  | { type: 'message.stream.completed' | 'message.stream.failed'; payload: StreamCompletedPayload };

export function mergeStreamText(current: string, chunk: string): string {
  if (!current) return chunk;
  if (chunk.startsWith(current)) return chunk;
  if (current.endsWith(chunk)) return current;
  return current + chunk;
}

/** Align with backend: snapshot (status=done) replaces; deltas append. */
export function mergeStreamPartContent(
  existing: string,
  incoming: string,
  part: DeStreamPart
): string {
  if (part.type === 'text' || part.type === 'thought') {
    if (part.status === 'done' && incoming !== undefined) {
      return incoming;
    }
    if (part.type === 'text' && part.status === 'running' && incoming === '') {
      return '';
    }
  }
  return mergeStreamText(existing, incoming);
}

function findAgentMessage(detail: DeEventDetail, messageId: string): DeMessageAgent | undefined {
  return detail.messages.find((m): m is DeMessageAgent => m.kind === 'agent' && m.id === messageId);
}

function upsertMessage(detail: DeEventDetail, msg: DeMessage): void {
  const i = detail.messages.findIndex((m) => m.id === msg.id);
  if (i >= 0) {
    detail.messages[i] = msg;
  } else {
    detail.messages = [...detail.messages, msg];
  }
}

function mergeAgentMessage(existing: DeMessageAgent | undefined, incoming: DeMessageAgent): DeMessageAgent {
  if (!existing) return incoming;
  return {
    ...existing,
    ...incoming,
    streamParts:
      incoming.streamParts && incoming.streamParts.length > 0
        ? incoming.streamParts
        : existing.streamParts,
    displayText: incoming.displayText ?? existing.displayText,
    protocolPayload: incoming.protocolPayload ?? existing.protocolPayload,
    protocolParseStatus: incoming.protocolParseStatus ?? existing.protocolParseStatus
  };
}

function hasToolPayload(value: unknown): boolean {
  if (value === undefined || value === null) return false;
  if (typeof value === 'string') return value.trim().length > 0;
  if (typeof value === 'object') return Object.keys(value as object).length > 0;
  return true;
}

export function applyAgentStreamEvent(detail: DeEventDetail, type: RealtimeEventType, payload: unknown): void {
  if (type === 'message.stream.started') {
    const p = payload as StreamStartedPayload;
    upsertMessage(detail, p.message);
    return;
  }

  if (type === 'message.stream.delta') {
    const p = payload as StreamDeltaPayload;
    const message = findAgentMessage(detail, p.messageId);
    if (!message) return;

    const parts = [...(message.streamParts ?? [])];
    const i = parts.findIndex((part) => part.id === p.part.id);
    if (i >= 0) {
      const existing = parts[i];
      parts[i] = {
        ...existing,
        ...p.part,
        content: mergeStreamPartContent(existing.content ?? '', p.part.content ?? '', p.part),
        toolInput: hasToolPayload(p.part.toolInput) ? p.part.toolInput : existing.toolInput,
        toolOutput: hasToolPayload(p.part.toolOutput) ? p.part.toolOutput : existing.toolOutput,
        toolCallId: p.part.toolCallId ?? existing.toolCallId
      };
    } else {
      parts.push(p.part);
    }
    parts.sort((a, b) => a.sequence - b.sequence);
    message.streamParts = parts;

    if (p.statusLabel) {
      message.statusLabel = p.statusLabel;
    }
    if (p.part.status === 'error') {
      message.status = 'running';
      message.statusLabel = '异常';
    }
    return;
  }

  if (type === 'message.stream.completed' || type === 'message.stream.failed') {
    const p = payload as StreamCompletedPayload;
    if (p.message?.kind === 'agent') {
      const existing = findAgentMessage(detail, p.message.id);
      const merged = mergeAgentMessage(existing, {
        ...p.message,
        summary: p.finalSummary || p.message.summary,
        status: p.status,
        statusLabel: p.statusLabel
      });
      upsertMessage(detail, merged);
      return;
    }
    if (p.message) {
      upsertMessage(detail, p.message);
    }
  }
}
