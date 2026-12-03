<script setup lang="ts">
import { computed, ref } from 'vue';
import type { DeDashboardDigitalWorkersSnapshot } from '@/types/dashboard';
import DigitalWorkersCatalogKpis from '@/components/dashboard/digital-workers/DigitalWorkersCatalogKpis.vue';
import DigitalWorkersStatusStrip from '@/components/dashboard/digital-workers/DigitalWorkersStatusStrip.vue';
import DigitalWorkersAgentRankingTable from '@/components/dashboard/digital-workers/DigitalWorkersAgentRankingTable.vue';
import DigitalWorkersResponseHistogram from '@/components/dashboard/digital-workers/DigitalWorkersResponseHistogram.vue';
import DigitalWorkersCollaborationPanel from '@/components/dashboard/digital-workers/DigitalWorkersCollaborationPanel.vue';
import {
  agentSelectOptions,
  formatDigitalWorkersDuration,
  formatDigitalWorkersRate,
  resolveExecutionContext
} from '@/utils/dashboardDigitalWorkers';

const props = defineProps<{
  snapshot: DeDashboardDigitalWorkersSnapshot;
}>();

const selectedAgentId = ref<string | null>(null);

const agentOptions = computed(() => agentSelectOptions(props.snapshot));

const executionContext = computed(() =>
  resolveExecutionContext(props.snapshot, selectedAgentId.value)
);

const responseBuckets = computed(() => {
  if (selectedAgentId.value) {
    return props.snapshot.responseTime.byAgent[selectedAgentId.value] ?? [];
  }
  return props.snapshot.responseTime.buckets;
});

function onSelectAgent(id: string) {
  selectedAgentId.value = selectedAgentId.value === id ? null : id;
}
</script>

<template>
  <div class="digital-workers-body">
    <section class="overview-section">
      <h2 class="overview-section__title">目录与运行态</h2>
      <DigitalWorkersCatalogKpis :catalog="snapshot.catalog" />
      <DigitalWorkersStatusStrip :catalog="snapshot.catalog" />
    </section>

    <section class="overview-section" aria-labelledby="dw-exec-title">
      <h2 id="dw-exec-title" class="overview-section__title">执行与耗时</h2>
      <div
        class="digital-workers-context"
        role="region"
        :aria-label="`${executionContext.label} 指标`"
      >
        <article class="dashboard-metric-tile dashboard-metric-tile--agent-picker">
          <span id="dw-agent-filter-label" class="dashboard-metric-tile__label">当前 Agent</span>
          <el-select
            v-model="selectedAgentId"
            class="dashboard-metric-tile__select"
            clearable
            placeholder="全部数字员工"
            size="default"
            aria-labelledby="dw-agent-filter-label"
          >
            <el-option
              v-for="opt in agentOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </article>
        <article class="dashboard-metric-tile">
          <span class="dashboard-metric-tile__label">节点成功率</span>
          <span class="dashboard-metric-tile__value">
            {{ formatDigitalWorkersRate(executionContext.stepSuccessRate) }}
          </span>
        </article>
        <article class="dashboard-metric-tile">
          <span class="dashboard-metric-tile__label">平均耗时</span>
          <span class="dashboard-metric-tile__value">
            {{ formatDigitalWorkersDuration(executionContext.averageDurationSeconds) }}
          </span>
        </article>
        <article class="dashboard-metric-tile">
          <span class="dashboard-metric-tile__label">待执行节点</span>
          <span class="dashboard-metric-tile__value">{{ executionContext.pendingStepCount }}</span>
        </article>
      </div>
      <div class="dashboard-trio-grid digital-workers-duo-grid">
        <DigitalWorkersResponseHistogram
          class="dash-card overview-panel"
          :buckets="responseBuckets"
          :agent-selected="!!selectedAgentId"
        />
        <section class="dash-card overview-panel">
          <header class="dashboard-panel-head">
            <h3 class="card-title">按角色耗时</h3>
            <p class="card-hint">已完成节点</p>
          </header>
          <div class="digital-workers-rank-wrap">
            <table v-if="snapshot.durationByRole.length" class="dashboard-rank-table">
              <thead>
                <tr>
                  <th scope="col">角色</th>
                  <th scope="col" class="dashboard-rank-table__num">样本</th>
                  <th scope="col" class="dashboard-rank-table__num">平均</th>
                  <th scope="col" class="dashboard-rank-table__num">中位</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in snapshot.durationByRole" :key="row.role">
                  <td>{{ row.role }}</td>
                  <td class="dashboard-rank-table__num">{{ row.count }}</td>
                  <td class="dashboard-rank-table__num">
                    {{ formatDigitalWorkersDuration(row.averageSeconds) }}
                  </td>
                  <td class="dashboard-rank-table__num">
                    {{ formatDigitalWorkersDuration(row.medianSeconds) }}
                  </td>
                </tr>
              </tbody>
            </table>
            <p v-else class="overview-empty__hint">暂无角色耗时数据</p>
          </div>
        </section>
      </div>
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">数字员工排行</h2>
      <DigitalWorkersAgentRankingTable
        :agents="snapshot.agents"
        :selected-agent-id="selectedAgentId"
        @select="onSelectAgent"
      />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">协同与风险</h2>
      <DigitalWorkersCollaborationPanel :snapshot="snapshot" />
    </section>
  </div>
</template>

<style scoped lang="scss">
.digital-workers-body {
  display: flex;
  flex-direction: column;
  gap: var(--de-space-5);
}

.dashboard-metric-tile--agent-picker {
  justify-content: flex-start;
  gap: var(--de-space-2);
  min-height: 80px;
}

.dashboard-metric-tile__select {
  width: 100%;

  :deep(.el-select__wrapper) {
    min-height: 36px;
    font-size: var(--de-font-sm);
    box-shadow: 0 0 0 1px var(--de-border) inset;
  }

  :deep(.el-select__selected-item) {
    font-weight: 600;
    color: var(--de-text);
  }
}
</style>
