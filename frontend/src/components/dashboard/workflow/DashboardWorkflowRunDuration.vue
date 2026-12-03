<script setup lang="ts">
import type {
  DeDashboardOverviewDurationStats,
  DeDashboardWorkflowDurationPercentiles,
} from '@/types/dashboard'
import { formatWorkflowDuration } from '@/utils/dashboardWorkflowExecution'

defineProps<{
  duration: DeDashboardOverviewDurationStats
  percentiles: DeDashboardWorkflowDurationPercentiles
}>()
</script>

<template>
  <section class="workflow-metric-panel" aria-labelledby="workflow-run-duration-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-run-duration-title" class="card-title">执行耗时</h2>
      <p class="card-hint">仅统计已完成的执行记录（有效时间戳）</p>
    </header>

    <div class="workflow-metric-panel__body">
      <div class="workflow-metric-panel__row workflow-metric-panel__row--primary">
        <article class="dashboard-metric-tile">
          <span class="dashboard-metric-tile__label">平均时长</span>
          <span class="dashboard-metric-tile__value">{{
            formatWorkflowDuration(duration.averageSeconds)
          }}</span>
        </article>
        <article class="dashboard-metric-tile">
          <span class="dashboard-metric-tile__label">中位数</span>
          <span class="dashboard-metric-tile__value">{{
            formatWorkflowDuration(duration.medianSeconds)
          }}</span>
        </article>
      </div>
      <div class="workflow-metric-panel__row workflow-metric-panel__row--percentiles">
        <article class="dashboard-metric-tile dashboard-metric-tile--compact">
          <span class="dashboard-metric-tile__label">50 分位</span>
          <span class="dashboard-metric-tile__value">{{
            formatWorkflowDuration(percentiles.p50Seconds)
          }}</span>
        </article>
        <article class="dashboard-metric-tile dashboard-metric-tile--compact">
          <span class="dashboard-metric-tile__label">90 分位</span>
          <span class="dashboard-metric-tile__value">{{
            formatWorkflowDuration(percentiles.p90Seconds)
          }}</span>
        </article>
        <article class="dashboard-metric-tile dashboard-metric-tile--compact">
          <span class="dashboard-metric-tile__label">99 分位</span>
          <span class="dashboard-metric-tile__value">{{
            formatWorkflowDuration(percentiles.p99Seconds)
          }}</span>
        </article>
      </div>
    </div>
  </section>
</template>

<style scoped lang="scss">
.workflow-metric-panel {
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

.workflow-metric-panel__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--de-space-3);
  min-height: 0;
  justify-content: space-between;
}

.workflow-metric-panel__row {
  display: grid;
  gap: var(--de-space-3);
}

.workflow-metric-panel__row--primary {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  flex: 1;
}

.workflow-metric-panel__row--percentiles {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  flex: 1;
}

:deep(.dashboard-metric-tile--compact) {
  min-height: 64px;

  .dashboard-metric-tile__value {
    font-size: var(--de-font-lg);
  }
}

@media (max-width: 520px) {
  .workflow-metric-panel__row--percentiles {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
