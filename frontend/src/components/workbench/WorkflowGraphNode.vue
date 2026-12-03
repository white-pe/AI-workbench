<script setup lang="ts">
import { Handle, Position, useNode, type NodeProps } from '@vue-flow/core';
import { computed } from 'vue';
import type { DeWorkflowStep } from '@/types/workbench';
import { workflowStatusTone } from '@/utils/workbenchDisplay';
import type { WorkflowGraphNodeData } from '@/utils/workflowGraphAdapter';

defineProps<NodeProps<WorkflowGraphNodeData>>();

const { node } = useNode<WorkflowGraphNodeData>();

const step = computed(() => node.data?.step as DeWorkflowStep | undefined);

const statusText = computed(() => {
  const s = step.value;
  if (!s) return '—';
  if (s.statusLabel) return s.statusLabel;
  if (s.state === 'done') return '已完成';
  if (s.state === 'active') return '执行中';
  if (s.state === 'skipped') return '未执行';
  return '待执行';
});

const isAlternate = computed(() => Boolean(node.data?.isAlternateBranch));

const tone = computed(() => workflowStatusTone(step.value?.statusLabel));
</script>

<template>
  <article
    v-if="step"
    class="wf-node"
    :data-state="step.state"
    :data-tone="tone"
  >
    <Handle type="target" :position="Position.Left" class="wf-handle" />
    <Handle type="source" :position="Position.Right" class="wf-handle" />
    <div class="wf-node-inner">
      <div class="wf-node-top">
        <span class="wf-node-dot" aria-hidden="true" />
        <span class="wf-node-role">{{ step.role }}</span>
        <span v-if="isAlternate" class="wf-node-branch-tag">备选</span>
        <span class="wf-node-state">{{ statusText }}</span>
      </div>
      <div class="wf-node-title">{{ step.title }}</div>
      <p class="wf-node-desc">{{ step.desc }}</p>
    </div>
  </article>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.wf-node {
  position: relative;
  width: 100%;
  height: auto;
  cursor: pointer;
}

.wf-handle {
  opacity: 0;
  width: 1px;
  height: 1px;
  min-width: 0;
  min-height: 0;
  border: none;
  background: transparent;
  pointer-events: none;
}

.wf-node-inner {
  width: 100%;
  min-width: 240px;
  box-sizing: border-box;
  padding: var(--space-4);
  border-radius: var(--radius-xl);
  border: 1px solid var(--color-border);
  background: var(--color-bg-elevated);
  display: grid;
  gap: var(--space-2);
  box-shadow: var(--shadow-card), var(--shadow-inset);
  transition:
    border-color var(--transition-base),
    box-shadow var(--transition-base),
    transform var(--transition-base);
}

@media (hover: hover) {
  .wf-node:hover .wf-node-inner {
    border-color: var(--color-primary-border);
    box-shadow: var(--shadow-elevated);
  }
}

@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .wf-node:hover .wf-node-inner {
    transform: translateY(-1px);
  }
}

.wf-node-top {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
  min-width: 0;
}

.wf-node-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--color-border-strong);
  flex-shrink: 0;
  margin-top: 3px;
}

.wf-node-role {
  @include text-label;
  text-transform: none;
  letter-spacing: 0.02em;
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}

.wf-node-branch-tag {
  @include status-pill('neutral');
  flex-shrink: 0;
  font-size: 10px;
}

.wf-node-state {
  @include status-pill('neutral');
  flex-shrink: 0;
}

.wf-node[data-state='skipped'] .wf-node-dot {
  background: var(--color-text-muted);
  opacity: 0.5;
}

.wf-node-title {
  font-family: var(--font-display);
  font-size: var(--de-font-md);
  font-weight: 700;
  color: var(--color-text);
  line-height: var(--de-leading-tight);
  letter-spacing: -0.02em;
  min-width: 0;
  overflow-wrap: anywhere;
}

.wf-node-desc {
  margin: 0;
  font-size: var(--de-font-sm);
  line-height: var(--de-leading-relaxed);
  color: var(--color-text-secondary);
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 5;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.wf-node[data-state='done'] .wf-node-inner {
  border-color: var(--color-success-border);
  @include state-glow('done');
}

.wf-node[data-state='done'] .wf-node-dot {
  background: var(--color-success);
}

.wf-node[data-state='done'] .wf-node-state {
  @include status-pill('done');
}

.wf-node[data-state='active'] .wf-node-inner {
  border-color: var(--color-primary-border);
  @include state-glow('active');
}

.wf-node[data-state='active'] .wf-node-dot {
  background: var(--color-primary);
  box-shadow: 0 0 0 4px var(--color-primary-soft);
}

.wf-node[data-state='active'] .wf-node-state {
  @include status-pill('active');
}

.wf-node[data-tone='pending'] .wf-node-inner {
  border-color: var(--color-warning-border);
  @include state-glow('pending');
}

.wf-node[data-tone='pending'] .wf-node-state {
  @include status-pill('pending');
}

.wf-node[data-tone='blocked'] .wf-node-inner {
  border-color: var(--color-danger-border);
  @include state-glow('danger');
}

.wf-node[data-tone='blocked'] .wf-node-state {
  @include status-pill('blocked');
}

.wf-node[data-tone='failed'] .wf-node-inner {
  border-color: var(--color-failed-border);
  @include state-glow('failed');
}

.wf-node[data-tone='failed'] .wf-node-state {
  @include status-pill('failed');
}
</style>
