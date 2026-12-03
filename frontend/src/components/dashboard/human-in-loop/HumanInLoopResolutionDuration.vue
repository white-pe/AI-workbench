<script setup lang="ts">
import type { DeDashboardHumanInLoopResolutionDuration } from '@/types/dashboard';
import { formatHumanInLoopDuration } from '@/utils/dashboardHumanInLoop';

defineProps<{
  duration: DeDashboardHumanInLoopResolutionDuration;
}>();
</script>

<template>
  <section class="dash-card overview-panel hitl-duration-panel" aria-labelledby="hitl-duration-title">
    <header class="dashboard-panel-head">
      <h2 id="hitl-duration-title" class="card-title">处理耗时</h2>
      <p class="card-hint">已解决待办从创建到结案的时长分布</p>
    </header>
    <div class="digital-workers-collab-inner-grid">
      <article class="dashboard-metric-tile dashboard-metric-tile--compact">
        <span class="dashboard-metric-tile__label">平均处理时长</span>
        <span class="dashboard-metric-tile__value">
          {{ formatHumanInLoopDuration(duration.averageSeconds) }}
        </span>
      </article>
      <article class="dashboard-metric-tile dashboard-metric-tile--compact">
        <span class="dashboard-metric-tile__label">P90 处理时长</span>
        <span class="dashboard-metric-tile__value">
          {{ formatHumanInLoopDuration(duration.p90Seconds) }}
        </span>
      </article>
    </div>
  </section>
</template>
