<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardOverviewBreakdownItem } from '@/types/dashboard';

const props = defineProps<{
  title: string;
  hint?: string;
  items: DeDashboardOverviewBreakdownItem[];
  emptyText?: string;
}>();

const maxCount = computed(() => Math.max(...props.items.map((item) => item.count), 1));

const rows = computed(() =>
  props.items.map((item, index) => ({
    ...item,
    rank: index + 1,
    percent: Math.round((item.count / maxCount.value) * 100)
  }))
);
</script>

<template>
  <section class="breakdown-card">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">{{ title }}</h2>
        <p v-if="hint" class="card-hint">{{ hint }}</p>
      </div>
    </header>
    <p v-if="!items.length" class="breakdown-empty">{{ emptyText ?? '暂无数据' }}</p>
    <ul v-else class="breakdown-list">
      <li v-for="row in rows" :key="row.id" class="breakdown-row">
        <div class="breakdown-row__meta">
          <span class="breakdown-row__label">
            <span class="breakdown-row__rank" :class="{ 'is-top': row.rank <= 3 }">{{ row.rank }}</span>
            <span class="breakdown-row__name" :title="row.label">{{ row.label }}</span>
          </span>
          <span class="breakdown-row__count">{{ row.count }}</span>
        </div>
        <div class="breakdown-track">
          <div class="breakdown-fill" :style="{ width: `${row.percent}%` }" />
        </div>
      </li>
    </ul>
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

.breakdown-empty {
  margin: 0;
  padding: var(--de-space-4) 0;
  text-align: center;
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
}

.breakdown-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--de-space-3);
}

.breakdown-row__meta {
  display: flex;
  justify-content: space-between;
  gap: var(--de-space-2);
  font-size: var(--de-font-sm);
  margin-bottom: 6px;
}

.breakdown-row__label {
  display: flex;
  align-items: center;
  gap: var(--de-space-2);
  min-width: 0;
}

.breakdown-row__rank {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: var(--de-radius-sm);
  font-size: 10px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--de-text-muted);
  background: var(--de-surface-2);
  border: 1px solid var(--de-border);

  &.is-top {
    color: var(--de-primary);
    background: var(--de-primary-soft);
    border-color: var(--de-primary-border);
  }
}

.breakdown-row__name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--de-text-secondary);
}

.breakdown-row__count {
  flex-shrink: 0;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--de-text);
}

.breakdown-track {
  @include overview.overview-bar-track(6px);
}

.breakdown-fill {
  @include overview.overview-bar-fill;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--de-primary) 70%, #fff),
    var(--de-primary)
  );
}
</style>
