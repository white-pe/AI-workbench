<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardRiskComplianceLifecycleCrossTab } from '@/types/dashboard';
import { labelRiskLifecycle } from '@/utils/dashboardRiskCompliance';

const props = defineProps<{
  crossTab: DeDashboardRiskComplianceLifecycleCrossTab;
}>();

const lifecycleIds = computed(() => props.crossTab.lifecycleColumns.map((col) => col.id));

const rows = computed(() =>
  props.crossTab.rows.map((row) => ({
    ...row,
    cells: lifecycleIds.value.map((lc) => ({
      lifecycle: lc,
      count: row.countsByLifecycle[lc] ?? 0
    }))
  }))
);

const columnTotals = computed(() => props.crossTab.lifecycleColumns);
</script>

<template>
  <section
    class="dash-card overview-panel risk-cross-tab-panel"
    aria-labelledby="risk-cross-tab-title"
  >
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 id="risk-cross-tab-title" class="card-title">风险等级 × 生命周期</h2>
        <p class="card-hint">行 = 事件历史最高风险；列 = 当前生命周期</p>
      </div>
    </header>
    <div class="hitl-window-table-wrap">
      <table class="hitl-window-table risk-cross-tab-table" aria-label="风险等级与生命周期交叉表">
        <thead>
          <tr>
            <th scope="col" class="risk-cross-tab-table__corner">风险等级</th>
            <th v-for="col in columnTotals" :key="col.id" scope="col">
              {{ labelRiskLifecycle(col.id) }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.level">
            <th scope="row">{{ row.levelLabel }}</th>
            <td
              v-for="cell in row.cells"
              :key="`${row.level}-${cell.lifecycle}`"
              :class="{ 'is-highlight': cell.count > 0 }"
            >
              {{ cell.count }}
            </td>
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
</style>
