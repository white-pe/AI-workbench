import type { DeMessageAgent, DeFileItem } from '@/types/workbench';
import type { AgentStreamTimelineItem } from '@/utils/workbenchDisplay';
import { COPAW_DECLARATION_PATH, COPAW_TOOL_OUTPUT } from './copawSendFile';

export function workerIngestMessage(
  overrides: Partial<DeMessageAgent> = {}
): DeMessageAgent {
  return {
    id: 'msg-worker',
    kind: 'agent',
    executionPhase: 'worker',
    streamParts: [],
    summary: '',
    statusLabel: '执行中',
    status: 'running',
    at: '10:00',
    author: 'Agent',
    ...overrides
  } as DeMessageAgent;
}

export function buildSendFileToolItem(
  overrides: {
    toolCallId?: string;
    filePath?: string;
    filename?: string;
  } = {}
): AgentStreamTimelineItem {
  const toolCallId = overrides.toolCallId ?? 'call_1';
  const filePath = overrides.filePath ?? COPAW_DECLARATION_PATH;
  const filename = overrides.filename ?? 'declaration.docx';
  const toolOutput =
    filePath === COPAW_DECLARATION_PATH
      ? COPAW_TOOL_OUTPUT
      : [
          {
            type: 'file',
            source: { type: 'url', url: `file://${filePath}` },
            filename
          }
        ];

  return {
    id: 'tool-1',
    kind: 'tool',
    sequence: 2,
    toolCall: {
      id: 'p-call',
      type: 'tool_call',
      toolName: 'send_file_to_user',
      toolCallId,
      toolInput: { file_path: filePath },
      sequence: 1,
      at: '10:00'
    },
    toolResult: {
      id: 'p-result',
      type: 'tool_result',
      toolName: 'send_file_to_user',
      toolCallId,
      toolOutput,
      status: 'done',
      sequence: 2,
      at: '10:01'
    }
  };
}

export function ingestPayloadForFile(
  file: DeFileItem,
  options: { eventId?: string; messageId?: string } = {}
) {
  return {
    eventId: options.eventId ?? 'evt-1',
    messageId: options.messageId ?? 'msg-worker',
    artifactRef: file.artifactRef!,
    name: file.name,
    file,
    accessUrl: file.accessUrl
  };
}
