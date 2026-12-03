<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardWorkflowNodeStats } from '@/types/dashboard';
import { formatWorkflowRate } from '@/utils/dashboardWorkflowExecution';

const props = defineProps<{
  nodeStats: DeDashboardWorkflowNodeStats;
}>();

const bars = computed(() => {
  const c = props.nodeStats.stateCounts;
  const total = c.total;
  const items = [
    { key: 'done', label: '已完成', tone: 'var(--de-success)', count: c.done },
    { key: 'active', label: '进行中', tone: 'var(--de-primary)', count: c.active },
    { key: 'pending', label: '待执行', tone: 'var(--de-warning)', count: c.pending },
    { key: 'skipped', label: '已跳过', tone: 'var(--de-text-muted)', count: c.skipped }
  ];
  return items.map((item) => ({
    ...item,
    percent: total > 0 ? Math.round((item.count / total) * 100) : 0
  }));
});
</script>

<template>
  <section class="node-states-card" aria-labelledby="workflow-node-states-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-node-states-title" class="card-title">节点状态</h2>
      <p class="card-hint node-states-hint">
        完成率 {{ formatWorkflowRate(nodeStats.completionRate) }} · 跳过率
        {{ formatWorkflowRate(nodeStats.skipRate) }}
      </p>
    </header>
    <ul class="bars">
      <li v-for="item in bars" :key="item.key" class="bar-row">
        <div class="bar-row__meta">
          <span class="bar-row__label">
            <span class="bar-row__dot" :style="{ background: item.tone }" aria-hidden="true" />
            {{ item.label }}
          </span>
          <span class="bar-row__count">{{ item.count }}</span>
        </div>
        <div class="bar-track">
          <div
            class="bar-fill"
            :style="{
              width: `${item.percent}%`,
              background: item.tone
            }"
          />
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.node-states-card {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
  height: 100%;
}

.dashboard-panel-head {
  flex-shrink: 0;
}

.node-states-hint {
  font-size: var(--de-font-xs);
  line-height: 1.35;
}

.bars {
  margin: 0;
  padding: 0;
  list-style: none;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--de-space-2);
  min-height: 0;
}

.bar-row {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 0;
}

.bar-row__meta {
  display: flex;
  justify-content: space-between;
  font-size: var(--de-font-sm);
  margin-bottom: 4px;
}

.bar-row__label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.bar-row__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.bar-track {
  @include overview.overview-bar-track(6px);
}

.bar-fill {
  @include overview.overview-bar-fill;
}
</style>
