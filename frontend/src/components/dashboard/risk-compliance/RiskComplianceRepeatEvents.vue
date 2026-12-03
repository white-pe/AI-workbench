<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardRiskComplianceRepeatAssessment } from '@/types/dashboard';

const props = defineProps<{
  repeat: DeDashboardRiskComplianceRepeatAssessment;
}>();

const rows = computed(() =>
  props.repeat.topEvents.map((item, index) => ({
    ...item,
    rank: index + 1
  }))
);
</script>

<template>
  <section class="dash-card overview-panel risk-repeat-panel" aria-labelledby="risk-repeat-title">
    <header class="card-hd dashboard-panel-head--split">
      <div class="card-hd-text">
        <h2 id="risk-repeat-title" class="card-title">重复评估任务</h2>
        <p class="card-hint">同一任务被审查超过 1 次的 Top 10</p>
      </div>
      <div class="digital-workers-panel-stat">
        <strong>{{ repeat.eventsWithMultiple }}</strong>
        <span>个任务</span>
      </div>
    </header>

    <p v-if="!rows.length" class="risk-repeat-empty">暂无重复评估任务</p>
    <div v-else class="hitl-window-table-wrap">
      <table class="hitl-window-table" aria-label="重复评估任务排行">
        <thead>
          <tr>
            <th scope="col">#</th>
            <th scope="col" class="risk-repeat-table__title-col">任务</th>
            <th scope="col">评估次数</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.eventId">
            <td>{{ row.rank }}</td>
            <th scope="row" class="risk-repeat-table__title-col" :title="row.eventId">
              {{ row.title }}
            </th>
            <td>{{ row.count }}</td>
          </tr>
        </tbody>
      </table>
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

.risk-repeat-empty {
  margin: 0;
  padding: var(--de-space-4) 0;
  text-align: center;
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
}
</style>
