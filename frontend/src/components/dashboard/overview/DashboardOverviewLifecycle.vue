<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardOverviewLifecycleItem } from '@/types/dashboard';
import { OVERVIEW_LIFECYCLE_LABELS, OVERVIEW_LIFECYCLE_TONES } from '@/utils/dashboardOverview';

const props = defineProps<{
  items: DeDashboardOverviewLifecycleItem[];
  total: number;
}>();

const bars = computed(() =>
  props.items.map((item) => {
    const percent = props.total > 0 ? Math.round((item.count / props.total) * 100) : 0;
    return {
      ...item,
      label: OVERVIEW_LIFECYCLE_LABELS[item.lifecycle] ?? item.lifecycle,
      tone: OVERVIEW_LIFECYCLE_TONES[item.lifecycle] ?? 'var(--de-primary)',
      percent
    };
  })
);
</script>

<template>
  <section class="lifecycle-card">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">生命周期分布</h2>
        <p class="card-hint">按任务生命周期统计</p>
      </div>
    </header>
    <ul class="bars">
      <li v-for="item in bars" :key="item.lifecycle" class="bar-row">
        <div class="bar-row__meta">
          <span class="bar-row__label">
            <span class="bar-row__dot" :style="{ background: item.tone }" aria-hidden="true" />
            {{ item.label }}
          </span>
          <span class="bar-row__stats">
            <span class="bar-row__count">{{ item.count }}</span>
            <span class="bar-row__percent">{{ item.percent }}%</span>
          </span>
        </div>
        <div class="bar-track">
          <div
            class="bar-fill"
            :style="{
              width: `${item.percent}%`,
              background: `linear-gradient(90deg, color-mix(in srgb, ${item.tone} 88%, #fff), ${item.tone})`
            }"
          />
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.lifecycle-card {
  min-width: 0;
}

.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.bars {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--de-space-3);
}

.bar-row__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--de-space-2);
  font-size: var(--de-font-sm);
  margin-bottom: 6px;
}

.bar-row__label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--de-text-secondary);
  min-width: 0;
}

.bar-row__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  box-shadow: 0 0 0 2px color-mix(in srgb, currentColor 12%, transparent);
}

.bar-row__stats {
  display: inline-flex;
  align-items: baseline;
  gap: var(--de-space-2);
  flex-shrink: 0;
}

.bar-row__count {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--de-text);
}

.bar-row__percent {
  min-width: 2.5em;
  text-align: right;
  font-size: var(--de-font-xs);
  font-variant-numeric: tabular-nums;
  color: var(--de-text-muted);
}

.bar-track {
  @include overview.overview-bar-track;
}

.bar-fill {
  @include overview.overview-bar-fill;
}
</style>
