<script setup lang="ts">
import MarkdownContent from '@/components/shared/MarkdownContent.vue';
import type { DeWorkflowStep } from '@/types/workbench';
import { useWorkbenchUiStore } from '@/store/workbenchUi';
import { workflowStatusTone } from '@/utils/workbenchDisplay';

defineProps<{
  steps: DeWorkflowStep[];
  clickable?: boolean;
}>();

const ui = useWorkbenchUiStore();

function workflowStateLabel(step: DeWorkflowStep) {
  if (step.statusLabel) return step.statusLabel;
  if (step.state === 'done') return '已完成';
  if (step.state === 'active') return '执行中';
  return '待执行';
}

function onStepClick(step: DeWorkflowStep) {
  ui.openWorkflowStepDetail(step);
}

function statusTone(step: DeWorkflowStep) {
  return workflowStatusTone(step.statusLabel);
}
</script>

<template>
  <ol class="timeline">
    <li
      v-for="(step, i) in steps"
      :key="step.id"
      class="step"
      :data-state="step.state"
      :data-tone="statusTone(step)"
      :class="{ clickable }"
      @click="clickable && onStepClick(step)"
    >
      <div class="step-rail" aria-hidden="true">
        <span class="step-dot">
          {{ i + 1 }}
        </span>
      </div>
      <div class="step-body">
        <div class="step-time">{{ step.time }}</div>
        <article class="step-card">
          <div class="step-card-head">
            <span class="step-index">节点 {{ i + 1 }}</span>
            <span class="step-status">{{ workflowStateLabel(step) }}</span>
          </div>
          <div class="step-role">{{ step.role }}</div>
          <div class="step-card-main">
            <h3 class="step-title">{{ step.title }}</h3>
            <MarkdownContent
              v-if="step.desc"
              :source="step.desc"
              preserve-line-breaks
              class="step-desc msg-summary--markdown"
            />
          </div>
        </article>
      </div>
    </li>
  </ol>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;
@use '@/styles/markdown-content' as md;

.timeline {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0;
}

.step {
  display: flex;
  gap: 12px;
  position: relative;
  min-width: 0;

  &.clickable {
    cursor: pointer;

    &:hover .step-card {
      border-color: var(--color-primary-border);
      box-shadow: var(--shadow-elevated);
    }

    @media (hover: hover) and (prefers-reduced-motion: no-preference) {
      &:hover .step-card {
        transform: translateY(-1px);
      }
    }
  }
}

.step-rail {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 20px;
  flex-shrink: 0;
  padding-top: 20px;
  position: relative;

  &::before {
    content: '';
    position: absolute;
    top: 0;
    bottom: 0;
    left: 50%;
    width: 2px;
    transform: translateX(-50%);
    background: linear-gradient(180deg, var(--color-border-strong), var(--color-border));
  }
}

.step-dot {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  border: 1px solid var(--color-border);
  background: var(--color-bg-elevated);
  color: var(--color-text-muted);
  font-size: 11px;
  font-weight: 700;
  box-shadow: var(--shadow-card);
  position: relative;
  z-index: 1;
}

.step:first-child .step-rail::before {
  top: 30px;
}

.step:last-child .step-rail::before {
  bottom: calc(100% - 30px);
}

.step[data-state='done'] .step-dot {
  background: var(--color-success);
  border-color: var(--color-success);
  color: var(--color-bg-elevated);
}

.step[data-state='active'] .step-dot {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: var(--color-bg-elevated);
  box-shadow: 0 0 0 3px var(--color-primary-soft);
}

.step-body {
  padding-bottom: 10px;
  min-width: 0;
  flex: 1;
}

.step-time {
  min-height: 18px;
  display: flex;
  align-items: center;
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-text-muted);
}

.step-card {
  min-width: 0;
  padding: 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-bg-elevated);
  box-shadow: var(--shadow-card);
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.step-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.step-index,
.step-status {
  display: inline-flex;
  align-items: center;
  min-height: 22px;
  border-radius: 999px;
  padding: 0 8px;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.step-index {
  color: var(--color-primary);
  background: var(--color-primary-soft);
}

.step-status {
  color: var(--color-text-secondary);
  background: var(--color-bg-page);
}

.step[data-state='done'] .step-status {
  @include status-pill('done');
}

.step[data-state='active'] .step-status {
  @include status-pill('active');
}

.step[data-tone='pending'] .step-card {
  border-color: var(--color-warning-border);
  @include state-glow('pending');
}

.step[data-tone='pending'] .step-status {
  @include status-pill('pending');
}

.step[data-tone='blocked'] .step-card {
  border-color: var(--de-danger-border);
}

.step[data-tone='blocked'] .step-status {
  @include status-pill('blocked');
}

.step[data-tone='failed'] .step-card {
  border-color: var(--de-failed-border);
}

.step[data-tone='failed'] .step-status {
  @include status-pill('failed');
}

.step-role {
  margin-bottom: 8px;
  @include text-label;
  text-transform: none;
  letter-spacing: 0.02em;
}

.step-card-main {
  padding-top: 8px;
  border-top: 1px solid var(--color-border);
}

.step-title {
  margin: 0;
  font-size: 14px;
  line-height: 1.35;
  font-weight: 700;
  color: var(--color-text);
}

.step-desc {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--color-text-secondary);
  overflow-wrap: anywhere;
  white-space: normal;

  :deep(.markdown-content) {
    @include md.markdown-content-block;
    font-size: inherit;
    line-height: inherit;
    color: inherit;
  }
}
</style>
