<script setup lang="ts">
import { computed } from 'vue';
import type { DeResponseTimeBucket } from '@/types/dashboard';
import {
  bucketBarClass,
  enrichResponseTimeBuckets,
  RESPONSE_TIME_FAST_MAX_SECONDS,
  RESPONSE_TIME_SLOW_MAX_SECONDS
} from '@/utils/responseTimeBuckets';

const props = withDefaults(
  defineProps<{
    buckets: DeResponseTimeBucket[];
    filters?: string[];
    modelValue?: string;
    showFilter?: boolean;
  }>(),
  {
    filters: () => [],
    modelValue: '全部',
    showFilter: true
  }
);

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void;
}>();

const filter = computed({
  get: () => props.modelValue,
  set: (value: string) => emit('update:modelValue', value)
});

const displayBuckets = computed(() => enrichResponseTimeBuckets(props.buckets));

const totalCount = computed(() => props.buckets.reduce((total, bucket) => total + bucket.count, 0));
const fastCount = computed(
  () =>
    props.buckets.find((bucket) => bucket.maxSeconds === RESPONSE_TIME_FAST_MAX_SECONDS)?.count ?? 0
);
const fastRate = computed(() =>
  totalCount.value ? Math.round((fastCount.value / totalCount.value) * 100) : 0
);
const slowCount = computed(
  () =>
    props.buckets.find((bucket) => bucket.maxSeconds === RESPONSE_TIME_SLOW_MAX_SECONDS)?.count ?? 0
);
const peakBucket = computed(
  () =>
    [...displayBuckets.value].sort((left, right) => right.count - left.count)[0]?.label ?? '—'
);

function percentage(count: number) {
  return totalCount.value ? Math.round((count / totalCount.value) * 100) : 0;
}

function barWidth(count: number) {
  return `${percentage(count)}%`;
}


</script>

<template>
  <section class="dash-card chart-card">
    <header class="card-hd chart-header">
      <div>
        <h2 class="card-title">响应耗时分布（分钟）</h2>
        <p class="card-hint">数字员工已完成任务的平均响应耗时</p>
      </div>
      <el-select v-if="showFilter" v-model="filter" class="chart-filter" size="small">
        <el-option v-for="item in filters" :key="item" :label="item" :value="item" />
      </el-select>
    </header>

    <template v-if="totalCount">
      <div class="chart-overview">
        <div class="primary-metric">
          <strong>{{ totalCount }}</strong>
          <span>有效样本</span>
        </div>
        <div class="metric">
          <strong>{{ fastRate }}%</strong>
          <span>3 分钟内响应</span>
        </div>
        <div class="metric" :class="{ warning: slowCount > 0 }">
          <strong>{{ slowCount }}</strong>
          <span>超 15 分钟</span>
        </div>
      </div>

      <div class="distribution" role="img" :aria-label="`响应耗时分布（分钟），共 ${totalCount} 个有效样本`">
        <div v-for="bucket in displayBuckets" :key="String(bucket.maxSeconds)" class="distribution-row">
          <span class="bucket-label">{{ bucket.label }}</span>
          <div class="bar-track">
            <div
              class="bar-fill"
              :class="bucketBarClass(bucket.maxSeconds)"
              :style="{ width: barWidth(bucket.count) }"
            />
          </div>
          <span class="bucket-value">{{ bucket.count }}</span>
          <span class="bucket-percent">{{ percentage(bucket.count) }}%</span>
        </div>
      </div>

      <footer class="chart-foot">
        <span>峰值区间</span>
        <strong>{{ peakBucket }}</strong>
      </footer>
    </template>
    <div v-else class="empty-state">暂无已完成任务的响应耗时数据</div>
  </section>
</template>

<style scoped lang="scss">
.chart-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.chart-header {
  align-items: flex-start;
  margin-bottom: 0 !important;
}

.chart-filter {
  width: 96px;

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--color-border) inset;
  }
}

.chart-overview {
  display: grid;
  grid-template-columns: 1.18fr 1fr 1fr;
  gap: 8px;
}

.primary-metric,
.metric {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  padding: 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-1);

  strong {
    color: var(--color-text);
    font-family: var(--font-mono);
    font-size: 19px;
    line-height: 1.15;
  }

  span {
    color: var(--color-text-muted);
    font-size: 11px;
    white-space: nowrap;
  }
}

.primary-metric {
  border-color: var(--color-primary-border);
  background: var(--color-primary-soft);

  strong {
    color: var(--color-primary);
  }
}

.metric.warning strong {
  color: var(--color-warning);
}

.distribution {
  display: flex;
  flex-direction: column;
  gap: 13px;
  padding: 11px 0 4px;
}

.distribution-row {
  display: grid;
  grid-template-columns: minmax(4.5rem, auto) minmax(0, 1fr) 25px 34px;
  align-items: center;
  gap: 8px;
}

.bucket-label,
.bucket-value,
.bucket-percent {
  font-size: 12px;
}

.bucket-label {
  color: var(--color-text-secondary);
}

.bucket-value {
  color: var(--color-text);
  font-family: var(--font-mono);
  font-weight: 600;
  text-align: right;
}

.bucket-percent {
  color: var(--color-text-muted);
  font-family: var(--font-mono);
  text-align: right;
}

.bar-track {
  height: 10px;
  overflow: hidden;
  border-radius: var(--radius-pill);
  background: var(--color-surface-2);
}

.bar-fill {
  min-width: 0;
  height: 100%;
  border-radius: inherit;
  transition: width var(--transition-base);

  &.is-fast {
    background: var(--color-primary);
  }

  &.is-watch {
    background: var(--color-warning);
  }

  &.is-slow {
    background: var(--color-danger);
  }
}

.chart-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--color-surface-1);
  color: var(--color-text-muted);
  font-size: 12px;

  strong {
    color: var(--color-text-secondary);
    font-family: var(--font-mono);
    font-size: 13px;
  }
}

.empty-state {
  flex: 1;
  min-height: 224px;
  display: grid;
  place-items: center;
  color: var(--color-text-muted);
  font-size: 13px;
  text-align: center;
}

@media (max-width: 760px) {
  .chart-overview {
    grid-template-columns: 1fr;
  }
}
</style>
