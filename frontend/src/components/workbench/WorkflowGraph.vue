<script setup lang="ts">
import { Controls } from '@vue-flow/controls';
import { VueFlow, type NodeChange, type NodeMouseEvent } from '@vue-flow/core';
import '@vue-flow/core/dist/style.css';
import '@vue-flow/core/dist/theme-default.css';
import '@vue-flow/controls/dist/style.css';
import { computed, markRaw, ref } from 'vue';
import WorkflowGraphNode from '@/components/workbench/WorkflowGraphNode.vue';
import WorkflowGraphViewport from '@/components/workbench/WorkflowGraphViewport.vue';
import { useWorkbenchUiStore } from '@/store/workbenchUi';
import type { DeWorkflowEdge, DeWorkflowStep } from '@/types/workbench';
import { workflowSpecToGraph } from '@/utils/workflowGraphAdapter';
import type { WorkflowGraphNodeData } from '@/utils/workflowGraphAdapter';

const props = withDefaults(
  defineProps<{
    steps: DeWorkflowStep[];
    workflowEdges?: DeWorkflowEdge[];
    focusOnMount?: boolean;
  }>(),
  { focusOnMount: true }
);

const emit = defineEmits<{
  'viewport-height': [height: number];
}>();

const ui = useWorkbenchUiStore();
const nodeTypes = { workflowStep: markRaw(WorkflowGraphNode) };
const viewportRef = ref<InstanceType<typeof WorkflowGraphViewport> | null>(null);
const viewportHeightReported = ref(false);

const graph = computed(() => workflowSpecToGraph(props.steps, props.workflowEdges));
const nodes = computed(() => graph.value.nodes);
const edges = computed(() => graph.value.edges);
const hasSteps = computed(() => props.steps.length > 0);

function onNodeClick(event: NodeMouseEvent) {
  const data = event.node.data as WorkflowGraphNodeData | undefined;
  if (!data?.step) return;
  ui.openWorkflowStepDetail(data.step);
}

async function reportViewportHeight() {
  const height = await viewportRef.value?.measureViewportHeightAfterLayout();
  if (height == null) return;
  emit('viewport-height', height);
  viewportHeightReported.value = true;
}

async function onNodesInitialized() {
  await reportViewportHeight();
  if (props.focusOnMount) {
    await viewportRef.value?.focusProgressContext();
    return;
  }
  await viewportRef.value?.refit();
}

function onNodesChange(changes: NodeChange[]) {
  if (viewportHeightReported.value) return;
  const hasDimensions = changes.some((change) => change.type === 'dimensions');
  if (!hasDimensions) return;
  void reportViewportHeight();
}
</script>

<template>
  <div class="workflow-graph">
    <p v-if="!hasSteps" class="workflow-graph__empty">暂无意图链节点</p>
    <VueFlow
      v-else
      :nodes="nodes"
      :edges="edges"
      class="workflow-graph__flow"
      :node-types="nodeTypes"
      :nodes-draggable="false"
      :nodes-connectable="false"
      :elements-selectable="true"
      :pan-on-drag="true"
      :pan-on-scroll="false"
      :zoom-on-scroll="true"
      :zoom-on-pinch="true"
      :zoom-on-double-click="false"
      :min-zoom="0.5"
      :max-zoom="1.75"
      :default-viewport="{ zoom: 1.1, x: 0, y: 0 }"
      @node-click="onNodeClick"
      @nodes-initialized="onNodesInitialized"
      @nodes-change="onNodesChange"
    >
      <WorkflowGraphViewport
        ref="viewportRef"
        :steps="steps"
        :workflow-edges="workflowEdges"
      />
      <Controls position="bottom-right" :show-interactive="false" />
    </VueFlow>
  </div>
</template>

<style scoped lang="scss">
.workflow-graph {
  width: 100%;
  height: 100%;
  min-height: 0;
}

.workflow-graph__empty {
  margin: 0;
  padding: 24px 8px;
  text-align: center;
  font-size: 13px;
  color: var(--color-text-muted);
}

.workflow-graph__flow {
  width: 100%;
  height: 100%;
  min-height: 0;
  background: var(--color-surface-1);
  border-radius: var(--radius-lg);
}

.workflow-graph__flow :deep(.vue-flow__container),
.workflow-graph__flow :deep(.vue-flow__viewport) {
  width: 100%;
  height: 100%;
}

.workflow-graph__flow :deep(.vue-flow__node) {
  padding: 0;
  border: none;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
}

.workflow-graph__flow :deep(.vue-flow__edge-path) {
  stroke: var(--color-border-strong);
  stroke-width: 2;
}

.workflow-graph__flow :deep(.vue-flow__edge.animated path) {
  stroke: var(--color-primary);
}

.workflow-graph__flow :deep(.vue-flow__controls) {
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  overflow: hidden;
}

.workflow-graph__flow :deep(.vue-flow__controls-button) {
  border-bottom-color: var(--color-border);
  background: var(--color-bg-elevated);
  color: var(--color-text-secondary);

  &:hover {
    background: var(--color-primary-soft);
    color: var(--color-primary);
  }
}
</style>
