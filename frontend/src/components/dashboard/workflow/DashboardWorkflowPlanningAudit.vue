<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardWorkflowPlanningStats } from '@/types/dashboard';

const props = defineProps<{
  planning: DeDashboardWorkflowPlanningStats;
}>();

const items = computed(() => [
  { key: 'spec', label: '编排版本累计', value: props.planning.specVersionCountTotal },
  { key: 'draftCreated', label: '重规划', value: props.planning.audit.draftCreated },
  { key: 'draftFailed', label: '规划失败', value: props.planning.audit.draftFailed },
  {
    key: 'planningBlocked',
    label: '风险阻断',
    value: props.planning.audit.planningBlockedByRisk
  },
  { key: 'completed', label: '流程完成', value: props.planning.audit.workflowCompleted },
  { key: 'failed', label: '流程失败', value: props.planning.audit.workflowFailed },
  { key: 'paused', label: '流程暂停', value: props.planning.audit.workflowPaused },
  { key: 'cancelled', label: '执行取消', value: props.planning.audit.executionCancelled }
]);
</script>

<template>
  <section class="audit-grid-card" aria-labelledby="workflow-planning-audit-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-planning-audit-title" class="card-title">审计日志统计</h2>
      <p class="card-hint">规划、执行与风险相关审计事件累计</p>
    </header>
    <ul class="audit-grid">
      <li v-for="item in items" :key="item.key" class="audit-cell">
        <span class="audit-cell__label">{{ item.label }}</span>
        <span class="audit-cell__value">{{ item.value }}</span>
      </li>
    </ul>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.audit-grid-card {
  min-width: 0;
}

.audit-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--de-space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.audit-cell {
  @include overview.overview-inner-tile;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.audit-cell__label {
  font-size: var(--de-font-xs);
  font-weight: 600;
  color: var(--de-text-muted);
}

.audit-cell__value {
  font-size: var(--de-font-xl);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 1100px) {
  .audit-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
