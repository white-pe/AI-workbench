import { describe, expect, it } from 'vitest';
import type { DeWorkflowEdge, DeWorkflowStep } from '@/types/workbench';
import { workflowSpecToGraph, workflowStepsToGraph } from '@/utils/workflowGraphAdapter';

function mgrStep(): DeWorkflowStep {
  return {
    id: 'w-mgr',
    time: '10:00',
    title: '任务理解与编排',
    desc: 'Manager 已完成意图链编排。',
    role: '协作编排经理',
    state: 'done',
    nodeId: 'manager',
    statusLabel: '已完成'
  };
}

function workerStep(nodeId: string, title: string): DeWorkflowStep {
  return {
    id: `w-${nodeId}`,
    time: '—',
    title,
    desc: `由 ${title} 执行。`,
    role: title,
    state: 'done',
    nodeId,
    agentId: nodeId,
    statusLabel: '已完成'
  };
}

describe('workflowSpecToGraph manager edge', () => {
  const steps = [
    mgrStep(),
    workerStep('node1', '采购审核'),
    workerStep('node2', '仓库收货核对'),
    workerStep('node3', '财务付款审核')
  ];

  const workflowEdges: DeWorkflowEdge[] = [
    { fromNodeId: 'node1', toNodeId: 'node2', kind: 'normal' },
    { fromNodeId: 'node2', toNodeId: 'node3', kind: 'normal' }
  ];

  it('linear path includes manager edge when no workflowEdges', () => {
    const { edges } = workflowStepsToGraph(steps);
    expect(edges.some((e) => e.source === 'w-mgr' && e.target === 'w-node1')).toBe(true);
  });

  it('workflowEdges path includes manager-to-first-worker edge', () => {
    const { edges, nodes } = workflowSpecToGraph(steps, workflowEdges);
    expect(nodes.some((n) => n.id === 'w-mgr')).toBe(true);
    expect(edges.some((e) => e.source === 'w-mgr' && e.target === 'w-node1')).toBe(true);
  });
});
