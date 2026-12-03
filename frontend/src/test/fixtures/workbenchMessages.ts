import type { DeMessageAgent } from '@/types/workbench';

export function agentMessage(overrides: Partial<DeMessageAgent> = {}): DeMessageAgent {
  return {
    id: 'msg-1',
    at: '10:00',
    kind: 'agent',
    author: 'Worker',
    authorRole: 'Agent',
    summary: '',
    status: 'done',
    statusLabel: '已完成',
    actorType: 'agent',
    streamParts: [],
    ...overrides
  };
}

export function workerMessage(overrides: Partial<DeMessageAgent> = {}): DeMessageAgent {
  return agentMessage({
    id: 'msg-worker',
    executionPhase: 'worker',
    ...overrides
  });
}

export function converterMessage(overrides: Partial<DeMessageAgent> = {}): DeMessageAgent {
  return agentMessage({
    id: 'msg-converter',
    executionPhase: 'converter',
    actorType: 'manager',
    author: 'Manager',
    authorRole: 'Manager',
    ...overrides
  });
}
