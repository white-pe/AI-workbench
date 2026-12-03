<script setup lang="ts">
import { computed } from 'vue';
import type { DeResponseTimeBucket } from '@/types/dashboard';
import {
  bucketBarClass,
  normalizeResponseTimeBuckets,
  responseTimeBucketKey
} from '@/utils/responseTimeBuckets';

const props = defineProps<{
  buckets: DeResponseTimeBucket[];
  agentSelected?: boolean;
}>();

const displayBuckets = computed(() => normalizeResponseTimeBuckets(props.buckets));
const totalCount = computed(() => props.buckets.reduce((sum, bucket) => sum + bucket.count, 0));

const histogramAriaLabel = computed(() => {
  if (!totalCount.value) return '响应耗时分布，暂无样本';
  const parts = displayBuckets.value
    .filter((b) => b.count > 0)
    .map((b) => `${b.label} ${b.count} 个，占 ${bucketPercent(b.count)}%`);
  return `响应耗时分布，共 ${totalCount.value} 个样本。${parts.join('；')}`;
});

function bucketPercent(count: number) {
  return totalCount.value ? Math.round((count / totalCount.value) * 100) : 0;
}

function barWidth(count: number) {
  return `${bucketPercent(count)}%`;
}
</script>

<template>
  <section class="histogram-panel" aria-labelledby="dw-histogram-title">
    <header class="histogram-panel__head">
      <div class="histogram-panel__titles">
        <h2 id="dw-histogram-title" class="card-title">响应耗时分布</h2>
        <p class="card-hint">
          {{ agentSelected ? '当前选中 Agent 的已完成节点' : '全部可见任务 · 分钟档' }}
        </p>
      </div>
      <div class="histogram-panel__total" :class="{ 'histogram-panel__total--muted': !totalCount }">
        <strong>{{ totalCount }}</strong>
        <span>样本</span>
      </div>
    </header>
    <div class="histogram-panel__chart" role="img" :aria-label="histogramAriaLabel">
      <template v-if="totalCount">
        <div
          v-for="bucket in displayBuckets"
          :key="responseTimeBucketKey(bucket.maxSeconds)"
          class="histogram-row"
        >
          <span class="histogram-row__label">{{ bucket.label }}</span>
          <div class="histogram-row__track">
            <div
              class="histogram-row__fill"
              :class="bucketBarClass(bucket.maxSeconds)"
              :style="{ width: barWidth(bucket.count) }"
            />
          </div>
          <span class="histogram-row__meta">
            <span class="histogram-row__count">{{ bucket.count }}</span>
            <span class="histogram-row__percent">{{ bucketPercent(bucket.count) }}%</span>
          </span>
        </div>
      </template>
      <p v-else class="histogram-panel__empty">暂无耗时样本</p>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as dw;

// 五档区间完整展示（含 >15M）；dash-card 上下 padding 须计入总高（border-box）
$histogram-row-gap: 6px;
$histogram-row-height: 28px;
$histogram-chart-height: calc(5 * #{$histogram-row-height} + 4 * #{$histogram-row-gap});
$histogram-head-min-height: 52px;
$histogram-content-height: calc(#{$histogram-head-min-height} + #{$histogram-chart-height});
$histogram-card-padding-y: calc(2 * var(--de-space-4));
$histogram-panel-height: calc(#{$histogram-content-height} + #{$histogram-card-padding-y});

.histogram-panel {
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
  min-height: $histogram-panel-height;
  height: auto;
  // 避免 overview-panel 裁切第五档；装饰线仍由 ::after 绘制
  overflow: visible;
}

.histogram-panel__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--de-space-3);
  flex: 0 0 auto;
  min-height: $histogram-head-min-height;
  box-sizing: border-box;
}

.histogram-panel__titles {
  min-width: 0;
}

.histogram-panel__total {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  flex-shrink: 0;

  strong {
    font-family: var(--de-font-display);
    font-size: var(--de-font-xl);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--de-text);
    line-height: 1;
  }

  span {
    font-size: var(--de-font-xs);
    color: var(--de-text-muted);
  }

  &--muted strong {
    color: var(--de-text-muted);
  }
}

.histogram-panel__chart {
  flex: 0 0 $histogram-chart-height;
  height: $histogram-chart-height;
  min-height: $histogram-chart-height;
  max-height: $histogram-chart-height;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  gap: $histogram-row-gap;
  box-sizing: border-box;
}

.histogram-row {
  display: grid;
  grid-template-columns: 76px 1fr minmax(64px, auto);
  gap: var(--de-space-3);
  align-items: center;
  flex: 0 0 $histogram-row-height;
  height: $histogram-row-height;
  min-height: $histogram-row-height;
}

.histogram-row__label {
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
}

.histogram-row__meta {
  display: flex;
  justify-content: flex-end;
  align-items: baseline;
  gap: 6px;
  font-variant-numeric: tabular-nums;
}

.histogram-row__count {
  font-size: var(--de-font-sm);
  font-weight: 600;
  color: var(--de-text-secondary);
}

.histogram-row__percent {
  font-size: var(--de-font-xs);
  color: var(--de-text-muted);
}

.histogram-row__track {
  @include dw.overview-bar-track(10px);
}

.histogram-row__fill {
  @include dw.overview-bar-fill;
  @include dw.overview-response-time-bar-tones;
}

.histogram-panel__empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0;
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
}
</style>
