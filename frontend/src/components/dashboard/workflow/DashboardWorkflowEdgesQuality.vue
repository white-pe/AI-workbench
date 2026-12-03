<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardWorkflowQualityStats } from '@/types/dashboard';
import { formatWorkflowRate } from '@/utils/dashboardWorkflowExecution';

const props = defineProps<{
  quality: DeDashboardWorkflowQualityStats;
}>();

const protocolBreakdownHint = computed(() => {
  const b = props.quality.protocolParseBreakdown;
  if (!b || props.quality.protocolParseFailedCount <= 0) return '';
  const parts: string[] = [];
  if (b.planningRisk) parts.push(`规划 ${b.planningRisk}`);
  if (b.converter) parts.push(`转换 ${b.converter}`);
  if (b.converterTimeout) parts.push(`超时 ${b.converterTimeout}`);
  if (b.converterManagerMissing) parts.push(`Manager 缺失 ${b.converterManagerMissing}`);
  if (!parts.length) return '';
  return parts.join(' · ');
});

const edgeItems = computed(() => [
  {
    key: 'condition',
    label: '条件边占比',
    value: formatWorkflowRate(props.quality.edgeKindRates.conditionRate)
  },
  {
    key: 'rollback',
    label: '回退边占比',
    value: formatWorkflowRate(props.quality.edgeKindRates.rollbackRate)
  },
  {
    key: 'normal',
    label: '普通边占比',
    value: formatWorkflowRate(props.quality.edgeKindRates.normalRate)
  },
  {
    key: 'total',
    label: '边总数',
    value: props.quality.edgeKindRates.totalEdges
  },
  {
    key: 'routing',
    label: '路由降级',
    value: props.quality.routingDeprecatedFallbackCount
  },
  {
    key: 'protocol',
    label: '协议解析失败',
    value: props.quality.protocolParseFailedCount
  }
]);
</script>

<template>
  <section class="quality-card" aria-labelledby="workflow-edges-quality-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-edges-quality-title" class="card-title">边类型与质量</h2>
      <p class="card-hint">流程边类型占比与审计质量指标</p>
    </header>
    <ul class="quality-grid">
      <li v-for="item in edgeItems" :key="item.key" class="quality-cell">
        <span class="quality-cell__label">{{ item.label }}</span>
        <span class="quality-cell__value">{{ item.value }}</span>
        <span
          v-if="item.key === 'protocol' && protocolBreakdownHint"
          class="quality-cell__hint"
          :title="protocolBreakdownHint"
        >
          {{ protocolBreakdownHint }}
        </span>
      </li>
    </ul>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.quality-card {
  min-width: 0;
}

.quality-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--de-space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.quality-cell {
  @include overview.overview-inner-tile;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.quality-cell__hint {
  font-size: var(--de-font-xs);
  color: var(--de-text-secondary);
  line-height: 1.35;
}

.quality-cell__label {
  font-size: var(--de-font-xs);
  font-weight: 600;
  color: var(--de-text-muted);
}

.quality-cell__value {
  font-size: var(--de-font-lg);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
</style>
