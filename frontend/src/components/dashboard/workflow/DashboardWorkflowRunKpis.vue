<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardWorkflowRunStats } from '@/types/dashboard';
import { formatWorkflowRate } from '@/utils/dashboardWorkflowExecution';

const props = defineProps<{
  runStats: DeDashboardWorkflowRunStats;
}>();

const cards = computed(() => [
  { key: 'total', label: '执行总数', value: props.runStats.total, tone: 'primary' },
  {
    key: 'success',
    label: '成功率',
    value: formatWorkflowRate(props.runStats.successRate),
    tone: 'success'
  },
  {
    key: 'failure',
    label: '失败率',
    value: formatWorkflowRate(props.runStats.failureRate),
    tone: 'danger'
  },
  {
    key: 'paused',
    label: '暂停率',
    value: formatWorkflowRate(props.runStats.pausedRate),
    tone: 'warning'
  },
  {
    key: 'cancelled',
    label: '取消率',
    value: formatWorkflowRate(props.runStats.cancelledRate),
    tone: 'info'
  },
  {
    key: 'highResume',
    label: '高续跑事件',
    value: props.runStats.highResumeEventCount,
    tone: 'warning'
  }
]);
</script>

<template>
  <section class="kpi-grid" aria-label="流程执行核心指标">
    <article
      v-for="card in cards"
      :key="card.key"
      class="kpi-card"
      :class="`kpi-card--${card.tone}`"
    >
      <span class="kpi-card__accent" aria-hidden="true" />
      <p class="kpi-card__label">{{ card.label }}</p>
      <p class="kpi-card__value">{{ card.value }}</p>
    </article>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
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
  &--danger {
    --kpi-accent: var(--de-danger);
  }
  &--warning {
    --kpi-accent: var(--de-warning);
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

@media (max-width: 900px) {
  .kpi-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 1400px) {
  .kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
