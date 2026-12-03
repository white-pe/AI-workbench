import { Position, type Edge, type Node } from '@vue-flow/core';
import type { DeWorkflowEdge, DeWorkflowStep } from '@/types/workbench';

export const WORKFLOW_NODE_WIDTH = 240;
/** @deprecated use WORKFLOW_NODE_MIN_HEIGHT; kept for layout estimates */
export const WORKFLOW_NODE_HEIGHT = 128;
export const WORKFLOW_NODE_MIN_HEIGHT = 128;
export const WORKFLOW_NODE_GAP = 48;
export const WORKFLOW_DESC_MAX_LINES = 5;
export const WORKFLOW_GRAPH_VIEWPORT_PADDING = 72;
/** 单行节点图在卡片内的推荐画布高度（节点高 + 上下留白） */
export const WORKFLOW_GRAPH_VIEWPORT_HEIGHT = WORKFLOW_NODE_MIN_HEIGHT + WORKFLOW_GRAPH_VIEWPORT_PADDING;
/** 分叉图推荐高度（主路径 + 备选一行的留白） */
export const WORKFLOW_GRAPH_BRANCH_VIEWPORT_HEIGHT =
  WORKFLOW_NODE_MIN_HEIGHT * 2 + WORKFLOW_NODE_GAP + WORKFLOW_GRAPH_VIEWPORT_PADDING;

export type WorkflowGraphNodeData = {
  step: DeWorkflowStep;
  isAlternateBranch?: boolean;
};

function stepForNodeId(steps: DeWorkflowStep[], nodeId: string): DeWorkflowStep | undefined {
  return steps.find((s) => s.nodeId === nodeId);
}

const MANAGER_GRAPH_NODE_ID = 'manager';
const MANAGER_STEP_ID = 'w-mgr';

function managerPreviewStep(steps: DeWorkflowStep[]): DeWorkflowStep | undefined {
  return steps.find((s) => s.id === MANAGER_STEP_ID || s.nodeId === MANAGER_GRAPH_NODE_ID);
}

/** Spec edges omit the synthetic manager preview node; bridge it to the next main-path worker. */
function appendManagerBridgeEdge(
  steps: DeWorkflowStep[],
  edges: Edge[],
  mainOrder: string[]
): void {
  const mgrStep = managerPreviewStep(steps);
  if (!mgrStep) return;
  if (edges.some((e) => e.source === mgrStep.id)) return;

  const mgrIndex = mainOrder.indexOf(MANAGER_GRAPH_NODE_ID);
  const nextNodeId =
    mgrIndex >= 0
      ? mainOrder[mgrIndex + 1]
      : mainOrder.find((nodeId) => nodeId !== MANAGER_GRAPH_NODE_ID);
  if (!nextNodeId) return;

  const targetStep = stepForNodeId(steps, nextNodeId);
  if (!targetStep) return;

  edges.unshift({
    id: `e-${MANAGER_GRAPH_NODE_ID}-${nextNodeId}`,
    source: mgrStep.id,
    target: targetStep.id,
    type: 'smoothstep',
    animated:
      mgrStep.state === 'active' ||
      targetStep.state === 'active' ||
      (mgrStep.state === 'done' && targetStep.state === 'pending')
  });
}

function isPassEdge(edge: DeWorkflowEdge): boolean {
  return edge.kind === 'normal' || (edge.condition?.includes("'pass'") ?? false);
}

function isReviseOrAltEdge(edge: DeWorkflowEdge): boolean {
  return edge.kind === 'condition' && !isPassEdge(edge);
}

function buildMainPathNodeIds(
  steps: DeWorkflowStep[],
  workflowEdges: DeWorkflowEdge[]
): { mainOrder: string[]; branchNodeIds: Set<string> } {
  const incoming = new Map<string, number>();
  for (const edge of workflowEdges) {
    incoming.set(edge.toNodeId, (incoming.get(edge.toNodeId) ?? 0) + 1);
  }

  const entry =
    steps.find((s) => s.nodeId && (incoming.get(s.nodeId) ?? 0) === 0)?.nodeId ??
    steps.find((s) => s.nodeId)?.nodeId;

  const mainOrder: string[] = [];
  const branchNodeIds = new Set<string>();
  const visited = new Set<string>();
  let current = entry ?? null;

  while (current && !visited.has(current)) {
    visited.add(current);
    mainOrder.push(current);
    const outs = workflowEdges.filter((e) => e.fromNodeId === current);
    for (const edge of outs) {
      if (isReviseOrAltEdge(edge)) {
        branchNodeIds.add(edge.toNodeId);
      }
    }
    const passEdge = outs.find((e) => isPassEdge(e));
    current = passEdge?.toNodeId ?? null;
  }

  for (const step of steps) {
    if (step.nodeId && !mainOrder.includes(step.nodeId) && !branchNodeIds.has(step.nodeId)) {
      mainOrder.push(step.nodeId);
    }
  }

  return { mainOrder, branchNodeIds };
}

/** 主路径 step id 列表（graph node id）；无 edges 时按 steps 顺序。 */
export function workflowMainPathStepIds(
  steps: DeWorkflowStep[],
  workflowEdges: DeWorkflowEdge[] | undefined
): string[] {
  if (!workflowEdges?.length) {
    return steps.map((s) => s.id);
  }

  const { mainOrder } = buildMainPathNodeIds(steps, workflowEdges);
  if (!mainOrder.length) {
    return steps.map((s) => s.id);
  }
  return mainOrder
    .map((nodeId) => stepForNodeId(steps, nodeId)?.id)
    .filter((id): id is string => Boolean(id));
}

export function workflowStepsToGraph(steps: DeWorkflowStep[]): {
  nodes: Node<WorkflowGraphNodeData>[];
  edges: Edge[];
} {
  const nodes: Node<WorkflowGraphNodeData>[] = steps.map((step, i) => ({
    id: step.id,
    type: 'workflowStep',
    position: { x: i * (WORKFLOW_NODE_WIDTH + WORKFLOW_NODE_GAP), y: 0 },
    data: { step },
    width: WORKFLOW_NODE_WIDTH,
    sourcePosition: Position.Right,
    targetPosition: Position.Left,
    draggable: false,
    selectable: true
  }));

  const edges: Edge[] = steps.slice(0, -1).map((step, i) => {
    const next = steps[i + 1];
    return {
      id: `e-${step.id}-${next.id}`,
      source: step.id,
      target: next.id,
      type: 'smoothstep',
      animated: step.state === 'active' || next.state === 'active'
    };
  });

  return { nodes, edges };
}

export function workflowSpecToGraph(
  steps: DeWorkflowStep[],
  workflowEdges: DeWorkflowEdge[] | undefined
): {
  nodes: Node<WorkflowGraphNodeData>[];
  edges: Edge[];
  hasBranchLayout: boolean;
} {
  if (!workflowEdges?.length) {
    const linear = workflowStepsToGraph(steps);
    return { ...linear, hasBranchLayout: false };
  }

  const { mainOrder, branchNodeIds } = buildMainPathNodeIds(steps, workflowEdges);

  const positions = new Map<string, { x: number; y: number }>();
  mainOrder.forEach((nodeId, index) => {
    positions.set(nodeId, {
      x: index * (WORKFLOW_NODE_WIDTH + WORKFLOW_NODE_GAP),
      y: 0
    });
  });

  let branchColumn = 0;
  for (const nodeId of branchNodeIds) {
    if (positions.has(nodeId)) continue;
    positions.set(nodeId, {
      x: branchColumn * (WORKFLOW_NODE_WIDTH + WORKFLOW_NODE_GAP) + (WORKFLOW_NODE_WIDTH + WORKFLOW_NODE_GAP) * 0.35,
      y: WORKFLOW_NODE_MIN_HEIGHT + WORKFLOW_NODE_GAP
    });
    branchColumn += 1;
  }

  const passTargets = new Set(
    workflowEdges.filter((e) => isPassEdge(e)).map((e) => e.toNodeId)
  );

  const nodes: Node<WorkflowGraphNodeData>[] = [];
  for (const [nodeId, pos] of positions) {
    const step = stepForNodeId(steps, nodeId);
    if (!step) continue;
    const isAlternateBranch =
      branchNodeIds.has(nodeId) && !passTargets.has(nodeId) && !mainOrder.slice(1).includes(nodeId);
    nodes.push({
      id: step.id,
      type: 'workflowStep',
      position: pos,
      data: { step, isAlternateBranch },
      width: WORKFLOW_NODE_WIDTH,
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      draggable: false,
      selectable: true
    });
  }

  for (const step of steps) {
    if (!step.nodeId || positions.has(step.nodeId)) continue;
    nodes.push({
      id: step.id,
      type: 'workflowStep',
      position: { x: nodes.length * (WORKFLOW_NODE_WIDTH + WORKFLOW_NODE_GAP), y: 0 },
      data: { step },
      width: WORKFLOW_NODE_WIDTH,
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      draggable: false,
      selectable: true
    });
  }

  const edges: Edge[] = [];
  for (const edge of workflowEdges) {
    const sourceStep = stepForNodeId(steps, edge.fromNodeId);
    const targetStep = stepForNodeId(steps, edge.toNodeId);
    if (!sourceStep || !targetStep) continue;
    edges.push({
      id: `e-${edge.fromNodeId}-${edge.toNodeId}`,
      source: sourceStep.id,
      target: targetStep.id,
      type: 'smoothstep',
      label: edge.label ?? edge.condition ?? undefined,
      animated:
        sourceStep.state === 'active' ||
        targetStep.state === 'active' ||
        (sourceStep.state === 'done' && targetStep.state === 'pending')
    });
  }

  appendManagerBridgeEdge(steps, edges, mainOrder);

  return {
    nodes,
    edges,
    hasBranchLayout: branchNodeIds.size > 0
  };
}
