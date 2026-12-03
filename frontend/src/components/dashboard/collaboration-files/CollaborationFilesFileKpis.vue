<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardCollaborationFilesFileTotals } from '@/types/dashboard';
import {
  formatCollaborationFilesBytes,
  formatLargeFileThresholdLabel
} from '@/utils/dashboardCollaborationFiles';

const props = defineProps<{
  totals: DeDashboardCollaborationFilesFileTotals;
}>();

const cards = computed(() => [
  { key: 'files', label: '文件总数', value: props.totals.fileCount, tone: 'primary' as const },
  { key: 'staged', label: '暂存文件', value: props.totals.stagedFileCount, tone: 'warning' as const },
  {
    key: 'bytes',
    label: '文件总大小',
    value: formatCollaborationFilesBytes(props.totals.totalBytes),
    tone: 'info' as const
  },
  {
    key: 'avg',
    label: '平均每事件文件',
    value: props.totals.averageFilesPerEvent.toFixed(2),
    tone: 'info' as const
  },
  {
    key: 'large',
    label: '大文件数',
    value: props.totals.largeFileCount,
    hint: formatLargeFileThresholdLabel(props.totals.largeFileThresholdBytes),
    tone: 'danger' as const
  }
]);
</script>

<template>
  <section class="dashboard-kpi-grid dashboard-kpi-grid--5" aria-label="文件概览">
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
