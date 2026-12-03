<script setup lang="ts">
import { computed } from 'vue';
import type {
  DeDashboardOverviewTimeWindowKey,
  DeDashboardOverviewWindowSummary
} from '@/types/dashboard';

const { timeWindow } = defineProps<{
  timeWindow: Record<string, DeDashboardOverviewWindowSummary>;
}>();

const cards = computed(() => {
  const order: { key: DeDashboardOverviewTimeWindowKey; label: string }[] = [
    { key: 'today', label: '今日' },
    { key: 'thisWeek', label: '本周' },
    { key: 'thisMonth', label: '本月' },
    { key: 'recent7Days', label: '近7天' },
    { key: 'recent30Days', label: '近30天' }
  ];
  return order
    .filter((item) => timeWindow[item.key] != null)
    .map((item) => ({
      key: item.key,
      label: item.label,
      created: timeWindow[item.key].created,
      completed: timeWindow[item.key].completed
    }));
});
</script>

<template>
  <section class="window-summary">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">时间窗口汇总</h2>
        <p class="card-hint">各时段新增与完成任务数</p>
      </div>
    </header>
    <div class="window-grid">
      <article v-for="card in cards" :key="card.key" class="window-card">
        <h3 class="window-card__title">{{ card.label }}</h3>
        <div class="window-card__metrics">
          <div class="window-metric">
            <span class="window-metric__label">新增</span>
            <span class="window-metric__value">{{ card.created }}</span>
          </div>
          <div class="window-metric window-metric--completed">
            <span class="window-metric__label">完成</span>
            <span class="window-metric__value">{{ card.completed }}</span>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.window-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: var(--de-space-3);
}

.window-card {
  @include overview.overview-inner-tile;
}

.window-card__title {
  margin: 0 0 var(--de-space-3);
  font-size: var(--de-font-sm);
  font-weight: 600;
  color: var(--de-text-secondary);
}

.window-card__metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--de-space-3);
}

.window-metric {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.window-metric__label {
  font-size: var(--de-font-xs);
  font-weight: 500;
  color: var(--de-text-muted);
}

.window-metric__value {
  font-family: var(--de-font-display);
  font-size: var(--de-font-xl);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
  color: var(--de-primary);
}

.window-metric--completed .window-metric__value {
  color: var(--de-success);
}

@media (max-width: 1200px) {
  .window-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .window-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
