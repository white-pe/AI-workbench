<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardRiskComplianceAssessmentTotals } from '@/types/dashboard';
import {
  formatRiskComplianceAverage,
  formatRiskComplianceRate
} from '@/utils/dashboardRiskCompliance';

const props = defineProps<{
  totals: DeDashboardRiskComplianceAssessmentTotals;
  scopeEventCount: number;
}>();

const cards = computed(() => [
  { key: 'total', label: '风险评估总次数', value: props.totals.total, tone: 'primary' },
  {
    key: 'block',
    label: '应阻断评估数',
    value: props.totals.shouldBlockCount,
    tone: 'danger'
  },
  {
    key: 'blockRate',
    label: '阻断率',
    value: formatRiskComplianceRate(props.totals.blockRate),
    tone: 'warning'
  },
  {
    key: 'highEvents',
    label: '高风险事件数',
    value: props.totals.highRiskEventCount,
    tone: 'danger'
  },
  { key: 'findings', label: '风险发现条目数', value: props.totals.findingsTotal, tone: 'info' },
  {
    key: 'avgFindings',
    label: '平均每评估发现数',
    value: formatRiskComplianceAverage(props.totals.avgFindingsPerAssessment),
    tone: 'info'
  },
  {
    key: 'attention',
    label: '待关注风险项数',
    value: props.totals.attentionCount,
    hint: '有风险结论的评估条数',
    tone: 'warning'
  },
  {
    key: 'required',
    label: '需人工处置评估数',
    value: props.totals.requiredHumanActionsCount,
    tone: 'warning'
  },
  {
    key: 'final',
    label: '最终复核通过率',
    value: formatRiskComplianceRate(props.totals.finalReviewPassRate),
    hint: `最终复核样本 ${props.totals.finalReviewTotal} 次 · 可见任务 ${props.scopeEventCount} 个`,
    tone: 'success'
  }
]);
</script>

<template>
  <section class="kpi-grid" aria-label="风险评估概览">
    <article
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :class="`kpi-card--${card.tone}`"
    >
      <span class="kpi-card__accent" aria-hidden="true" />
      <p class="kpi-card__label">{{ card.label }}</p>
      <p class="kpi-card__value">{{ card.value }}</p>
      <p v-if="card.hint" class="kpi-card__hint">{{ card.hint }}</p>
    </article>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--de-space-3);
}

.kpi-card {
  @include surface-card(var(--de-space-3) var(--de-space-4));
  position: relative;
  overflow: hidden;
  border-color: color-mix(in srgb, var(--kpi-accent, var(--de-primary)) 22%, var(--de-border));
  background: linear-gradient(
    145deg,
    color-mix(in srgb, var(--kpi-accent, var(--de-primary)) 7%, var(--de-surface-0)) 0%,
    var(--de-surface-0) 55%
  );
  transition:
    border-color var(--de-transition-base),
    box-shadow var(--de-transition-base),
    transform var(--de-transition-base);

  @media (hover: hover) {
    &:hover {
      transform: translateY(-1px);
      box-shadow: var(--de-shadow-elevated), var(--de-shadow-inset);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    &:hover {
      transform: none;
    }
  }

  &--primary {
    --kpi-accent: var(--de-primary);
  }
  &--success {
    --kpi-accent: var(--de-success);
  }
  &--warning {
    --kpi-accent: var(--de-warning);
  }
  &--danger {
    --kpi-accent: var(--de-danger);
  }
  &--info {
    --kpi-accent: var(--de-info);
  }
}

.kpi-card__accent {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: var(--kpi-accent, var(--de-primary));
}

.kpi-card__label {
  margin: 0;
  font-size: var(--de-font-sm);
  font-weight: 600;
  color: var(--de-text-secondary);
}

.kpi-card__value {
  margin: var(--de-space-2) 0 0;
  font-family: var(--de-font-display);
  font-size: var(--de-font-2xl);
  line-height: var(--de-leading-tight);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.03em;
  color: var(--de-text);
}

.kpi-card__hint {
  margin: var(--de-space-2) 0 0;
  font-size: var(--de-font-xs);
  line-height: 1.35;
  color: var(--de-text-muted);
}

@media (max-width: 1200px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .kpi-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
