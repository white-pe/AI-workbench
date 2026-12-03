<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardCollaborationFilesMessageTotals } from '@/types/dashboard';

const props = defineProps<{
  totals: DeDashboardCollaborationFilesMessageTotals;
  scopeEventCount: number;
}>();

const cards = computed(() => [
  {
    key: 'total',
    label: '消息总数',
    value: props.totals.totalCount,
    hint: `可见任务 ${props.scopeEventCount} 个 · 不含 summary`,
    tone: 'primary' as const
  },
  { key: 'user', label: '用户消息', value: props.totals.userTextCount, tone: 'info' as const },
  { key: 'agent', label: 'Agent 消息', value: props.totals.agentCount, tone: 'info' as const },
  {
    key: 'planning',
    label: '规划消息',
    value: props.totals.planningCount,
    hint: '历史 planning kind',
    tone: 'warning' as const
  }
]);
</script>

<template>
  <section class="dashboard-kpi-grid dashboard-kpi-grid--4" aria-label="消息概览">
    <article
      v-for="card in cards"
      :key="card.key"
      class="dashboard-kpi-card"
      :class="`dashboard-kpi-card--${card.tone}`"
    >
      <span class="dashboard-kpi-card__accent" aria-hidden="true" />
      <p class="dashboard-kpi-card__label">{{ card.label }}</p>
      <p class="dashboard-kpi-card__value">{{ card.value }}</p>
      <p v-if="card.hint" class="dashboard-kpi-card__hint">{{ card.hint }}</p>
    </article>
  </section>
</template>
