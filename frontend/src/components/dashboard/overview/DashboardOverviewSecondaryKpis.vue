<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardOverviewTotals } from '@/types/dashboard';

const props = defineProps<{
  totals: DeDashboardOverviewTotals;
}>();

const cards = computed(() => [
  {
    key: 'sessionUnplanned',
    label: '规划中',
    value: props.totals.sessionUnplannedCount
  },
  {
    key: 'hasPendingHumanAction',
    label: '待人工处理',
    value: props.totals.hasPendingHumanAction
  },
  {
    key: 'cancelRequested',
    label: '取消请求',
    value: props.totals.cancelRequested
  },
  {
    key: 'hasParticipantsCount',
    label: '有协作者',
    value: props.totals.hasParticipantsCount
  },
  {
    key: 'boundDataSourceCount',
    label: '已绑数据源',
    value: props.totals.boundDataSourceCount
  }
]);
</script>

<template>
  <section class="secondary-kpi-grid" aria-label="辅助指标">
    <article v-for="card in cards" :key="card.key" class="secondary-kpi-card">
      <div class="secondary-kpi-card__text">
        <p class="secondary-kpi-card__label">{{ card.label }}</p>
      </div>
      <p class="secondary-kpi-card__value">{{ card.value }}</p>
    </article>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.secondary-kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: var(--de-space-3);
}

.secondary-kpi-card {
  @include overview.overview-inner-tile;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--de-space-3);
  min-height: 52px;
}

.secondary-kpi-card__label {
  margin: 0;
  font-size: var(--de-font-xs);
  font-weight: 600;
  line-height: var(--de-leading-normal);
  color: var(--de-text-secondary);
}

.secondary-kpi-card__value {
  margin: 0;
  flex-shrink: 0;
  font-family: var(--de-font-display);
  font-size: var(--de-font-lg);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--de-text);
}

@media (max-width: 1200px) {
  .secondary-kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .secondary-kpi-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
