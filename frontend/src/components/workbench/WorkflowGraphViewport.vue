<script setup lang="ts">
import { useVueFlow } from '@vue-flow/core';
import { nextTick } from 'vue';
import type { DeWorkflowEdge, DeWorkflowStep } from '@/types/workbench';
import {
  WORKFLOW_GRAPH_VIEWPORT_PADDING,
  WORKFLOW_NODE_GAP,
  WORKFLOW_NODE_MIN_HEIGHT,
  workflowSpecToGraph
} from '@/utils/workflowGraphAdapter';
import { resolveFocusContextNodeIds } from '@/utils/workflowGraphFocus';

const props = defineProps<{
  steps: DeWorkflowStep[];
  workflowEdges?: DeWorkflowEdge[];
}>();

const { fitView, getNodes } = useVueFlow();

function waitFrames(count = 2): Promise<void> {
  return new Promise((resolve) => {
    let remaining = count;
    const tick = () => {
      remaining -= 1;
      if (remaining <= 0) {
        resolve();
        return;
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
}

function nodeHeight(node: { dimensions?: { height?: number } }): number {
  const measured = node.dimensions?.height ?? 0;
  return measured > 0 ? measured : WORKFLOW_NODE_MIN_HEIGHT;
}

function measureGraphViewportHeight(): number {
  const nodes = getNodes.value;
  if (!nodes.length) {
    return WORKFLOW_NODE_MIN_HEIGHT + WORKFLOW_GRAPH_VIEWPORT_PADDING;
  }

  const graphMeta = workflowSpecToGraph(props.steps, props.workflowEdges);
  let mainRowMax = WORKFLOW_NODE_MIN_HEIGHT;
  let branchRowMax = 0;

  for (const node of nodes) {
    const height = nodeHeight(node);
    if ((node.position.y ?? 0) <= 0) {
      mainRowMax = Math.max(mainRowMax, height);
    } else {
      branchRowMax = Math.max(branchRowMax, height);
    }
  }

  let total = mainRowMax;
  if (graphMeta.hasBranchLayout && branchRowMax > 0) {
    total += WORKFLOW_NODE_GAP + branchRowMax;
  }

  return Math.max(WORKFLOW_NODE_MIN_HEIGHT, total) + WORKFLOW_GRAPH_VIEWPORT_PADDING;
}

async function refit() {
  if (!props.steps.length) return;
  await nextTick();
  await waitFrames();
  void fitView({
    padding: { x: 10, y: 12 },
    minZoom: 1.08,
    maxZoom: 1.75,
    duration: 200,
    includeHiddenNodes: false
  });
}

async function focusProgressContext() {
  if (!props.steps.length) return;

  const contextIds = resolveFocusContextNodeIds(props.steps, props.workflowEdges);
  await nextTick();
  await waitFrames();

  if (!contextIds.length) {
    await refit();
    return;
  }

  void fitView({
    nodes: contextIds,
    padding: { x: 48, y: 24 },
    minZoom: 0.85,
    maxZoom: 1.5,
    duration: 280,
    includeHiddenNodes: false
  });
}

async function measureViewportHeightAfterLayout(): Promise<number> {
  await nextTick();
  await waitFrames();
  return measureGraphViewportHeight();
}

defineExpose({
  refit,
  focusProgressContext,
  measureGraphViewportHeight,
  measureViewportHeightAfterLayout
});
</script>

<template />
