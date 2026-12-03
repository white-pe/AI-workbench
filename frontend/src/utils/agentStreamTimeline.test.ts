import { describe, expect, it } from 'vitest';
import { isAgentStreamStepExpanded } from '@/composables/useAgentStreamStepExpansion';
import { agentMessage } from '@/test/fixtures/workbenchMessages';
import {
  buildAgentStreamTimeline,
  partitionInterleavedStreamTimeline,
  processTimelineItemSummary,
  shouldUseInterleavedStreamLayout,
  type AgentStreamTimelineItem
} from '@/utils/workbenchDisplay';

describe('interleaved agent stream timeline', () => {
  it('includes text parts ordered by sequence', () => {
    const message = agentMessage({
      streamParts: [
        {
          id: 't1',
          type: 'text',
          content: '第一段',
          sequence: 1,
          status: 'done',
          at: '10:00'
        },
        {
          id: 'tool-1',
          type: 'tool_call',
          toolName: 'read_file',
          sequence: 2,
          status: 'done',
          at: '10:01'
        },
        {
          id: 't2',
          type: 'text',
          content: '第二段',
          sequence: 3,
          status: 'done',
          at: '10:02'
        }
      ]
    });
    const items = buildAgentStreamTimeline(message);
    expect(items.map((i) => i.kind)).toEqual(['text', 'tool', 'text']);
  });

  it('uses interleaved layout for worker agent messages only', () => {
    expect(
      shouldUseInterleavedStreamLayout(
        agentMessage({
          actorType: 'agent',
          streamParts: [
            { id: 't1', type: 'text', content: 'hi', sequence: 1, status: 'done', at: '10:00' }
          ]
        })
      )
    ).toBe(true);
    expect(shouldUseInterleavedStreamLayout(agentMessage({ actorType: 'agent' }))).toBe(false);
    expect(
      shouldUseInterleavedStreamLayout(
        agentMessage({
          actorType: 'manager',
          protocolPayload: { type: 'manager_plan' },
          protocolParseStatus: 'parsed'
        })
      )
    ).toBe(false);
  });

  it('does not use interleaved layout for risk monitor audit messages without stream', () => {
    expect(
      shouldUseInterleavedStreamLayout(
        agentMessage({
          authorRole: '风险监控',
          nodeId: 'risk:task_submission',
          displayText: '任务提交审查：检查通过。',
          summary: '任务提交审查：检查通过。',
          protocolPayload: { type: 'risk_assessment', overallRiskLevel: 'none', summary: 'ok' },
          protocolParseStatus: 'parsed'
        })
      )
    ).toBe(false);
  });

  it('partitions protocol panels to footer', () => {
    const items: AgentStreamTimelineItem[] = [
      {
        id: 't1',
        kind: 'text',
        sequence: 1,
        part: {
          id: 'p1',
          type: 'text',
          content: 'hi',
          sequence: 1,
          status: 'done',
          at: '10:00'
        }
      },
      { id: 'msg-1-protocol', kind: 'protocol', sequence: 2 }
    ];
    const { streamItems, footerItems } = partitionInterleavedStreamTimeline(items);
    expect(streamItems.some((i) => i.kind === 'text')).toBe(true);
    expect(footerItems.some((i) => i.kind === 'protocol')).toBe(true);
  });

  it('does not add protocol timeline item for parsed agent_result', () => {
    const message = agentMessage({
      protocolPayload: {
        type: 'agent_result',
        status: 'DONE',
        summary: 'ok',
        structuredData: { result: 'done' }
      },
      protocolParseStatus: 'parsed',
      streamParts: [
        { id: 't1', type: 'text', content: 'hi', sequence: 1, status: 'done', at: '10:00' }
      ]
    });
    const kinds = buildAgentStreamTimeline(message).map((i) => i.kind);
    expect(kinds).toContain('text');
    expect(kinds).not.toContain('protocol');
  });

  it('includes running thought parts before content arrives', () => {
    const message = agentMessage({
      status: 'running',
      actorType: 'manager',
      streamParts: [
        {
          id: 'th1',
          type: 'thought',
          content: '',
          sequence: 1,
          status: 'running',
          at: '10:00'
        }
      ]
    });
    const items = buildAgentStreamTimeline(message);
    expect(items).toHaveLength(1);
    expect(items[0].kind).toBe('thought');
  });

  it('expands only the latest process step while message is running', () => {
    const items = [
      {
        id: 'th1',
        kind: 'thought' as const,
        sequence: 1,
        part: { id: 'p1', type: 'thought' as const, content: 'a', sequence: 1, at: '10:00' }
      },
      {
        id: 'th2',
        kind: 'thought' as const,
        sequence: 2,
        part: { id: 'p2', type: 'thought' as const, content: 'b', sequence: 2, at: '10:01' }
      }
    ];
    expect(isAgentStreamStepExpanded(items, items[0], 'running')).toBe(false);
    expect(isAgentStreamStepExpanded(items, items[1], 'running')).toBe(true);
    expect(isAgentStreamStepExpanded(items, items[1], 'done')).toBe(false);
  });

  it('collapses thought when a later text segment appears in stream items', () => {
    const items = [
      {
        id: 'th1',
        kind: 'thought' as const,
        sequence: 1,
        part: {
          id: 'p1',
          type: 'thought' as const,
          content: '分析任务',
          sequence: 1,
          status: 'done' as const,
          at: '10:00'
        }
      },
      {
        id: 't1',
        kind: 'text' as const,
        sequence: 2,
        part: {
          id: 'p2',
          type: 'text' as const,
          content: '规划要点…',
          sequence: 2,
          status: 'running' as const,
          at: '10:01'
        }
      }
    ];
    expect(isAgentStreamStepExpanded(items, items[0], 'running')).toBe(false);
  });

  it('summarizes thought and tool rows with Chinese labels', () => {
    expect(
      processTimelineItemSummary({
        id: 'th',
        kind: 'thought',
        sequence: 1,
        part: { id: 'p', type: 'thought', content: 'x', sequence: 1, at: '10:00' }
      })
    ).toBe('思考');
    expect(
      processTimelineItemSummary({
        id: 'tl',
        kind: 'tool',
        sequence: 2,
        toolCall: {
          id: 'c',
          type: 'tool_call',
          toolName: 'read_file',
          sequence: 2,
          at: '10:01'
        }
      })
    ).toBe('工具 · 读文件');
  });
});
