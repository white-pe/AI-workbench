<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardRiskComplianceFlowInterruption } from '@/types/dashboard';

const props = defineProps<{
  flow: DeDashboardRiskComplianceFlowInterruption;
}>();

const cards = computed(() => [
  {
    key: 'unresolved',
    label: '当前风险阻断待办',
    value: props.flow.unresolvedRiskPending,
    hint: '未解决的风险监控待办',
    tone: 'danger' as const
  },
  {
    key: 'historical',
    label: '历史风险阻断待办',
    value: props.flow.historicalRiskPending,
    hint: '含已解除记录',
    tone: 'warning' as const
  },
  {
    key: 'planning',
    label: '规划阶段风险阻断',
    value: props.flow.planningBlockedByRiskAudit,
    hint: '规划被风险结论拦截次数',
    tone: 'primary' as const
  }
]);
</script>

<template>
  <section class="dash-card overview-panel risk-flow-panel" aria-labelledby="risk-flow-title">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 id="risk-flow-title" class="card-title">流程阻断</h2>
        <p class="card-hint">风险监控写入的待办与规划阶段拦截</p>
      </div>
    </header>
    <div class="digital-workers-context digital-workers-collab-summary">
      <article
        v-for="card in cards"
        :key="card.key"
        class="dashboard-metric-tile dashboard-metric-tile--compact"
        :class="{
          'dashboard-metric-tile--tone-primary': card.tone === 'primary',
          'dashboard-metric-tile--tone-warning': card.tone === 'warning',
          'dashboard-metric-tile--tone-danger': card.tone === 'danger'
        }"
      >
        <span class="dashboard-metric-tile__label">{{ card.label }}</span>
        <span class="dashboard-metric-tile__value">{{ card.value }}</span>
        <span class="dashboard-metric-tile__hint">{{ card.hint }}</span>
      </article>
    </div>
  </section>
</template>

<style scoped lang="scss">
.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.card-hd {
  flex-shrink: 0;
  margin-bottom: var(--de-space-3);
}

.risk-flow-panel {
  min-width: 0;
}
</style>
