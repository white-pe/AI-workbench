<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardRiskComplianceAuditCounts } from '@/types/dashboard';

const props = defineProps<{
  audit: DeDashboardRiskComplianceAuditCounts;
}>();

const cards = computed(() => [
  {
    key: 'protocol',
    label: '风险协议解析失败',
    value: props.audit.riskProtocolParseFailed,
    hint: '风险监控 Agent 输出解析失败',
    tone: 'warning' as const
  },
  {
    key: 'planning',
    label: '规划风险阻断（审计）',
    value: props.audit.planningBlockedByRisk,
    hint: '与流程阻断中规划拦截计数一致',
    tone: 'primary' as const
  }
]);
</script>

<template>
  <section class="dash-card overview-panel risk-audit-panel" aria-labelledby="risk-audit-title">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 id="risk-audit-title" class="card-title">审计计数</h2>
        <p class="card-hint">协议解析与规划阻断留痕</p>
      </div>
    </header>
    <div class="digital-workers-context digital-workers-collab-summary">
      <article
        v-for="card in cards"
        :key="card.key"
        class="dashboard-metric-tile dashboard-metric-tile--compact"
        :class="{
          'dashboard-metric-tile--tone-primary': card.tone === 'primary',
          'dashboard-metric-tile--tone-warning': card.tone === 'warning'
        }"
      >
        <span class="dashboard-metric-tile__label">{{ card.label }}</span>
        <span
          class="dashboard-metric-tile__value"
          :class="{ 'dashboard-metric-tile__value--emphasis': card.key === 'protocol' && card.value > 0 }"
        >
          {{ card.value }}
        </span>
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

.risk-audit-panel {
  min-width: 0;
}
</style>
