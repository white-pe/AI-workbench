<script setup lang="ts">
import { computed } from 'vue'
import type { DeDashboardWorkflowRunStatusItem } from '@/types/dashboard'
import {
  WORKFLOW_RUN_STATUS_LABELS,
  WORKFLOW_RUN_STATUS_TONES,
} from '@/utils/dashboardWorkflowExecution'

const props = defineProps<{
  statusBreakdown: DeDashboardWorkflowRunStatusItem[]
}>()

const totalCount = computed(() =>
  props.statusBreakdown.reduce((sum, item) => sum + item.count, 0),
)

function statusLabel(status: string): string {
  const key = status as keyof typeof WORKFLOW_RUN_STATUS_LABELS
  return WORKFLOW_RUN_STATUS_LABELS[key] ?? status
}

function statusColor(status: string): string {
  const key = status as keyof typeof WORKFLOW_RUN_STATUS_TONES
  return WORKFLOW_RUN_STATUS_TONES[key] ?? 'var(--de-text-muted)'
}

function barPercent(item: DeDashboardWorkflowRunStatusItem): number {
  if (totalCount.value <= 0) return 0
  return Math.min(100, Math.round((item.count / totalCount.value) * 100))
}

function displayPercent(item: DeDashboardWorkflowRunStatusItem): string {
  if (totalCount.value <= 0) return '0%'
  return `${barPercent(item)}%`
}
</script>

<template>
  <section class="workflow-status-panel" aria-labelledby="workflow-run-status-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-run-status-title" class="card-title">执行状态分布</h2>
      <p class="card-hint">按流程执行状态统计</p>
    </header>

    <ul class="workflow-status-list" role="list">
      <li
        v-for="item in statusBreakdown"
        :key="item.status"
        class="workflow-status-row"
      >
        <span class="workflow-status-row__dot" :style="{ background: statusColor(item.status) }" />
        <span class="workflow-status-row__label">{{ statusLabel(item.status) }}</span>
        <div class="workflow-status-row__bar-wrap">
          <div
            class="workflow-status-row__bar"
            :style="{
              width: `${barPercent(item)}%`,
              background: statusColor(item.status),
            }"
          />
        </div>
        <span class="workflow-status-row__stats">
          <span class="workflow-status-row__count">{{ item.count }}</span>
          <span class="workflow-status-row__sep" aria-hidden="true">·</span>
          <span class="workflow-status-row__pct">{{ displayPercent(item) }}</span>
        </span>
      </li>
    </ul>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.workflow-status-panel {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
  height: 100%;
}

.dashboard-panel-head {
  flex-shrink: 0;
}

.workflow-status-list {
  list-style: none;
  margin: 0;
  padding: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--de-space-3);
  min-height: 0;
}

.workflow-status-row {
  display: grid;
  flex: 1;
  grid-template-columns: 8px minmax(72px, auto) 1fr auto;
  align-items: center;
  gap: var(--de-space-2) var(--de-space-3);
  min-height: 0;
}

.workflow-status-row__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.workflow-status-row__label {
  font-size: var(--de-font-sm);
  font-weight: 500;
  color: var(--de-text);
  white-space: nowrap;
}

.workflow-status-row__bar-wrap {
  @include overview.overview-bar-track;
}

.workflow-status-row__bar {
  @include overview.overview-bar-fill;
}

.workflow-status-row__stats {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  min-width: 5.5rem;
  justify-content: flex-end;
}

.workflow-status-row__count {
  font-size: var(--de-font-sm);
  font-weight: 600;
  color: var(--de-text);
}

.workflow-status-row__sep {
  color: var(--de-text-muted);
  font-weight: 400;
}

.workflow-status-row__pct {
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
}
</style>
