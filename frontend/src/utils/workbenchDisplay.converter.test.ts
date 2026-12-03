import { describe, expect, it } from 'vitest';
import type { DeAgentResultPayload, DeMessage, DeWorkflowRunView } from '@/types/workbench';
import {
  agentMessage,
  converterMessage,
  workerMessage
} from '@/test/fixtures/workbenchMessages';
import {
  agentDisplaySummary,
  buildAgentStreamTimeline,
  findAgentMessageForStep,
  hasStructuredDataToShow,
  isManagerPlanningCard,
  managerClarificationTextFromAgent,
  managerPlanViewFromAgent,
  resolveHumanRequestForAgentMessage,
  shouldUseRawTextPassthrough,
  textSegmentDisplayBody
} from '@/utils/workbenchDisplay';

const converterRun: DeWorkflowRunView = {
  runId: 'run-1',
  status: 'running',
  converterPipeline: true
};

describe('converter pipeline display', () => {
  it('enables raw passthrough for worker agent messages only', () => {
    const worker = workerMessage({ executionPhase: 'worker' });
    const converter = converterMessage();
    expect(shouldUseRawTextPassthrough(worker, converterRun)).toBe(true);
    expect(shouldUseRawTextPassthrough(converter, converterRun)).toBe(false);
    expect(shouldUseRawTextPassthrough(worker, null)).toBe(true);
  });

  it('uses raw passthrough for archived single-message runs', () => {
    const archivedRun: DeWorkflowRunView = {
      runId: 'run-old',
      status: 'completed',
      converterPipeline: false
    };
    const legacyAgent = agentMessage({
      protocolPayload: { type: 'agent_result', status: 'OK', summary: 'done' },
      protocolParseStatus: 'parsed'
    });
    expect(shouldUseRawTextPassthrough(legacyAgent, archivedRun)).toBe(true);
  });

  it('renders worker markdown code fences without protocol stripping', () => {
    const segment = `**商品项1（S4418R028Y19）：**
\`\`\`
S4418R028Y19 | 型号:S4418R028Y19
\`\`\`
**商品项2（TCF-020-T3R）：**`;
    const worker = agentMessage({
      executionPhase: 'worker',
      streamParts: [
        {
          id: 't1',
          type: 'text',
          content: segment,
          sequence: 1,
          status: 'done',
          at: '10:00'
        }
      ]
    });
    expect(textSegmentDisplayBody(worker.streamParts![0], worker, converterRun)).toBe(segment);
  });

  it.each([
    { status: 'running' as const, executionPhase: 'worker' as const, expected: '用户可见原文' },
    { status: 'running' as const, executionPhase: undefined, expected: '规划中', author: '协作编排经理', actorType: 'manager' as const }
  ])('agentDisplaySummary while running ($executionPhase)', ({ status, executionPhase, expected, author, actorType }) => {
    const running = agentMessage({
      status,
      executionPhase,
      author: author ?? 'Worker',
      authorRole: author ? 'Manager' : 'Agent',
      actorType: actorType ?? 'agent',
      streamParts: [
        {
          id: 't1',
          type: 'text',
          content: executionPhase === 'worker' ? '用户可见原文' : '正在整理规划要点…',
          sequence: 1,
          status: 'running',
          at: '10:00'
        }
      ]
    });
    const run = executionPhase === 'worker' ? converterRun : null;
    expect(agentDisplaySummary(running, run)).toBe(expected);
  });

  it('shows legacy worker JSON while streaming instead of hiding it', () => {
    const json = '{"type":"agent_result","status":"OK","summary":"进行中"}';
    const running = agentMessage({
      status: 'running',
      streamParts: [
        {
          id: 't1',
          type: 'text',
          content: json,
          sequence: 1,
          status: 'running',
          at: '10:00'
        }
      ]
    });
    expect(textSegmentDisplayBody(running.streamParts![0], running, null)).toBe(json);
    expect(agentDisplaySummary(running, null)).toBe(json);
  });

  it('preserves archived single-message protocol text after completion', () => {
    const archivedRun: DeWorkflowRunView = {
      runId: 'run-old',
      status: 'completed',
      converterPipeline: false
    };
    const content = '说明文字\n{"type":"agent_result","status":"OK","summary":"完成"}';
    const done = agentMessage({
      status: 'done',
      streamParts: [
        {
          id: 't1',
          type: 'text',
          content,
          sequence: 1,
          status: 'done',
          at: '10:00'
        }
      ]
    });
    expect(textSegmentDisplayBody(done.streamParts![0], done, archivedRun)).toBe(content);
  });

  it('keeps manager planning card body separate from clarification protocol', () => {
    const message = agentMessage({
      author: '协作编排经理',
      authorRole: 'Manager',
      actorType: 'manager',
      displayText: '我需要先阅读技能文档以了解正确的输出格式。',
      protocolPayload: {
        type: 'manager_clarification',
        clarificationText: '请提供您想要打开的网页 URL。'
      },
      protocolParseStatus: 'parsed'
    });
    expect(isManagerPlanningCard(message)).toBe(true);
    expect(agentDisplaySummary(message)).toBe('');
    expect(managerClarificationTextFromAgent(message)).toBe('请提供您想要打开的网页 URL。');
  });

  it('does not replace manager plan body with planningText', () => {
    const message = agentMessage({
      author: '协作编排经理',
      authorRole: 'Manager',
      actorType: 'manager',
      displayText: '整体规划说明',
      protocolPayload: {
        type: 'manager_plan',
        planningText: '整体规划说明',
        workflowSpec: { nodes: [] },
        riskReview: '无'
      },
      protocolParseStatus: 'parsed',
      streamParts: [
        {
          id: 't1',
          type: 'text',
          content: '我先梳理任务边界。\n```json\n{"type":"manager_plan"}\n```',
          sequence: 1,
          status: 'done',
          at: '10:00'
        }
      ]
    });
    expect(agentDisplaySummary(message)).toBe('我先梳理任务边界。');
  });

  it('prefers displayText on converter card', () => {
    const converter = agentMessage({
      id: 'msg-converter',
      executionPhase: 'converter',
      actorType: 'manager',
      displayText: '节点摘要',
      protocolPayload: {
        type: 'agent_result',
        status: 'OK',
        summary: '协议内 summary'
      } as DeAgentResultPayload
    });
    expect(agentDisplaySummary(converter, converterRun)).toBe('节点摘要');
  });

  it('findAgentMessageForStep prefers converter message', () => {
    const messages: DeMessage[] = [
      agentMessage({ id: 'w1', nodeId: 'node_a', executionPhase: 'worker' }),
      agentMessage({
        id: 'w1-converter',
        nodeId: 'node_a',
        executionPhase: 'converter',
        actorType: 'manager',
        displayText: 'converter 卡'
      })
    ];
    const step = {
      id: 'step-a',
      time: '10:00',
      title: '步骤',
      desc: '',
      role: 'Agent',
      nodeId: 'node_a',
      messageId: 'w1-converter',
      state: 'done' as const,
      statusLabel: '已完成'
    };
    const linked = findAgentMessageForStep(messages, step);
    expect(linked?.id).toBe('w1-converter');
    expect(linked?.displayText).toBe('converter 卡');
  });

  it('resolveHumanRequestForAgentMessage from converter NEED_HUMAN', () => {
    const converter = agentMessage({
      executionPhase: 'converter',
      actorType: 'manager',
      protocolPayload: {
        type: 'agent_result',
        status: 'NEED_HUMAN',
        summary: '需确认',
        questions: [{ reason: '缺少箱单', questionKind: 'open' }]
      }
    });
    const pending = resolveHumanRequestForAgentMessage(converter);
    expect(pending?.status).toBe('NEED_HUMAN');
    expect(pending?.questions?.[0]?.reason).toBe('缺少箱单');
    expect(pending?.source).toBe('agent_result');
  });

  it('worker timeline excludes protocol panel', () => {
    const worker = agentMessage({
      executionPhase: 'worker',
      protocolParseStatus: 'parsed',
      protocolPayload: {
        type: 'agent_result',
        status: 'OK',
        summary: 'x',
        structuredData: { comparisonStatus: 'matched' }
      },
      streamParts: [
        { id: 't1', type: 'text', content: '正文', sequence: 1, status: 'done', at: '10:00' }
      ]
    });
    const kinds = buildAgentStreamTimeline(worker).map((i) => i.kind);
    expect(kinds).not.toContain('protocol');
  });

  it('converter missing parse status may show protocol_invalid', () => {
    const converter = agentMessage({
      executionPhase: 'converter',
      actorType: 'manager',
      protocolParseStatus: 'missing',
      streamParts: []
    });
    const kinds = buildAgentStreamTimeline(converter).map((i) => i.kind);
    expect(kinds).toContain('protocol_invalid');
  });

  it('hasStructuredDataToShow is false for empty v2 structuredData', () => {
    expect(
      hasStructuredDataToShow({
        type: 'agent_result',
        status: 'OK',
        summary: '完成',
        structuredData: {}
      })
    ).toBe(false);
  });
});

describe('managerPlanViewFromAgent', () => {
  it('maps workflowSpec node descriptions to stepDescriptions', () => {
    const message = agentMessage({
      protocolPayload: {
        type: 'manager_plan',
        planningText: '整体规划',
        workflowSpec: {
          nodes: [
            {
              kind: 'agent',
              title: '材料核对',
              description: '核对发票与合同字段',
              agent_name: '报关员'
            },
            {
              kind: 'control',
              title: '网关'
            },
            {
              kind: 'agent',
              title: '生成报关单',
              description: '基于核对结果起草',
              agent_name: '报关员'
            }
          ]
        },
        riskReview: '无'
      }
    });
    const view = managerPlanViewFromAgent(message);
    expect(view).not.toBeNull();
    expect(view!.planSteps).toEqual(['材料核对', '生成报关单']);
    expect(view!.stepDescriptions).toEqual(['核对发票与合同字段', '基于核对结果起草']);
  });
});
