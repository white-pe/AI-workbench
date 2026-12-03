<script setup lang="ts">
import type { DeDashboardWorkflowQualityStats } from '@/types/dashboard';
import { formatWorkflowDuration, formatWorkflowRate } from '@/utils/dashboardWorkflowExecution';

defineProps<{
  quality: DeDashboardWorkflowQualityStats;
}>();
</script>

<template>
  <section class="acceptance-card" aria-labelledby="workflow-acceptance-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-acceptance-title" class="card-title">验收与首次执行</h2>
      <p class="card-hint">首次执行成功且流程完成后的验收转化</p>
    </header>
    <dl class="acceptance-grid">
      <div class="acceptance-item">
        <dt>首次执行成功率</dt>
        <dd>{{ formatWorkflowRate(quality.acceptance.firstRunSuccessRate) }}</dd>
      </div>
      <div class="acceptance-item">
        <dt>验收转化率</dt>
        <dd>{{ formatWorkflowRate(quality.acceptance.acceptanceConversionRate) }}</dd>
      </div>
      <div class="acceptance-item">
        <dt>验收等待（平均）</dt>
        <dd>
          {{ formatWorkflowDuration(quality.acceptance.acceptanceWaitDuration.averageSeconds) }}
        </dd>
      </div>
      <div class="acceptance-item">
        <dt>验收等待（中位）</dt>
        <dd>
          {{ formatWorkflowDuration(quality.acceptance.acceptanceWaitDuration.medianSeconds) }}
        </dd>
      </div>
    </dl>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.acceptance-card {
  min-width: 0;
}

.acceptance-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--de-space-3);
  margin: 0;
}

.acceptance-item {
  @include overview.overview-inner-tile;
  margin: 0;

  dt {
    margin: 0;
    font-size: var(--de-font-xs);
    font-weight: 600;
    color: var(--de-text-muted);
  }

  dd {
    margin: 6px 0 0;
    font-size: var(--de-font-xl);
    font-weight: 700;
  }
}

@media (max-width: 1100px) {
  .acceptance-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
