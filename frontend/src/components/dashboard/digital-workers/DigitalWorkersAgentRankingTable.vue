<script setup lang="ts">
import type { DeDashboardDigitalWorkersAgentRow } from '@/types/dashboard';
import {
  displayStatusLabel,
  displayStatusPillClass,
  formatDigitalWorkersDuration,
  formatDigitalWorkersRate
} from '@/utils/dashboardDigitalWorkers';

defineProps<{
  agents: DeDashboardDigitalWorkersAgentRow[];
  selectedAgentId: string | null;
}>();

const emit = defineEmits<{
  (event: 'select', agentId: string): void;
}>();
</script>

<template>
  <section class="dash-card overview-panel ranking-panel" aria-labelledby="dw-ranking-title">
    <header class="dashboard-panel-head">
      <div>
        <h2 id="dw-ranking-title" class="card-title">数字员工排行</h2>
        <p class="card-hint">点击行可与「当前 Agent」选择器联动；支持键盘 Enter 选择</p>
      </div>
    </header>
    <div class="digital-workers-rank-wrap">
      <table class="dashboard-rank-table dashboard-rank-table--interactive">
        <thead>
          <tr>
            <th scope="col">名称</th>
            <th scope="col">状态</th>
            <th scope="col" class="dashboard-rank-table__num">参与事件</th>
            <th scope="col" class="dashboard-rank-table__num">执行次数</th>
            <th scope="col" class="dashboard-rank-table__num">成功率</th>
            <th scope="col" class="dashboard-rank-table__num">均耗时</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in agents"
            :key="row.id"
            :class="{ 'is-selected': selectedAgentId === row.id }"
            :aria-selected="selectedAgentId === row.id"
            tabindex="0"
            @click="emit('select', row.id)"
            @keydown.enter.prevent="emit('select', row.id)"
          >
            <td>{{ row.label }}</td>
            <td>
              <span :class="displayStatusPillClass(row.displayStatus)">
                {{ displayStatusLabel(row.displayStatus) }}
              </span>
            </td>
            <td class="dashboard-rank-table__num">{{ row.eventsParticipated }}</td>
            <td class="dashboard-rank-table__num">{{ row.stepExecutions }}</td>
            <td class="dashboard-rank-table__num">
              {{ formatDigitalWorkersRate(row.stepSuccessRate) }}
            </td>
            <td class="dashboard-rank-table__num">
              {{ formatDigitalWorkersDuration(row.averageDurationSeconds) }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped lang="scss">
.ranking-panel {
  display: flex;
  flex-direction: column;
  min-height: 280px;
}
</style>
