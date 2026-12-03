<script setup lang="ts">
import type { DeDashboardOverviewDurationStats } from '@/types/dashboard';
import { formatOverviewDuration } from '@/utils/dashboardOverview';

defineProps<{
  duration: DeDashboardOverviewDurationStats;
}>();
</script>

<template>
  <section class="duration-card">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">任务存活时长</h2>
        <p class="card-hint">仅统计已完成任务（创建 → 完成）</p>
      </div>
    </header>
    <div class="duration-grid">
      <article class="duration-metric">
        <span class="duration-metric__label">平均</span>
        <span class="duration-metric__value">{{
          formatOverviewDuration(duration.averageSeconds)
        }}</span>
      </article>
      <article class="duration-metric">
        <span class="duration-metric__label">中位</span>
        <span class="duration-metric__value">{{
          formatOverviewDuration(duration.medianSeconds)
        }}</span>
      </article>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.duration-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  box-sizing: border-box;
}

.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.card-hd {
  flex-shrink: 0;
}

.duration-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--de-space-3);
}

.duration-metric {
  @include overview.overview-inner-tile;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-height: 80px;
  padding-block: var(--de-space-3);
  justify-content: center;
}

.duration-metric__label {
  font-size: var(--de-font-xs);
  font-weight: 600;
  color: var(--de-text-muted);
}

.duration-metric__value {
  font-family: var(--de-font-display);
  font-size: var(--de-font-xl);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
  color: var(--de-text);
}
</style>
