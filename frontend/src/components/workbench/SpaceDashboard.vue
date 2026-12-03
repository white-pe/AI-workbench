<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { getEventDashboardSnapshot } from '@/api/dashboard';
import DigitalWorkerStatus from '@/components/dashboard/DigitalWorkerStatus.vue';
import RiskMonitor from '@/components/dashboard/RiskMonitor.vue';
import ResponseTimeChart from '@/components/dashboard/ResponseTimeChart.vue';
import WorkflowGraph from '@/components/workbench/WorkflowGraph.vue';
import { WORKFLOW_GRAPH_VIEWPORT_HEIGHT } from '@/utils/workflowGraphAdapter';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import type { DeAgentRunStatus, DeDashboardSnapshot, DeRiskItem } from '@/types/dashboard';

const EMPTY_SNAPSHOT: DeDashboardSnapshot = {
  workers: { total: 0, rows: [] },
  risks: { total: 0, items: [] },
  responseTime: { filters: ['全部', '运行中', '在线', '离线'], buckets: [] },
  generatedAt: ''
};

const eventStore = useWorkbenchEventStore();
const snapshot = ref<DeDashboardSnapshot>(EMPTY_SNAPSHOT);
const riskItems = ref<DeRiskItem[]>([]);
const loading = ref(false);
const loadError = ref('');
const statusFilter = ref('全部');

const filterToStatus: Record<string, DeAgentRunStatus | 'all'> = {
  全部: 'all',
  运行中: 'running',
  在线: 'online',
  离线: 'offline'
};

const dashboardStatus = computed(() => filterToStatus[statusFilter.value] ?? 'all');
const filterOptions = computed(() => snapshot.value.responseTime.filters);
const graphViewportHeight = ref(WORKFLOW_GRAPH_VIEWPORT_HEIGHT);

function onGraphViewportHeight(height: number) {
  graphViewportHeight.value = height;
}

async function loadDashboard(refreshRisks = true) {
  const eventId = eventStore.currentEventId;
  if (!eventId) {
    snapshot.value = EMPTY_SNAPSHOT;
    riskItems.value = [];
    return;
  }

  loading.value = true;
  loadError.value = '';
  try {
    const data = await getEventDashboardSnapshot(eventId, {
      status: dashboardStatus.value,
      limitWorkers: 7,
      limitRisks: 4
    });
    if (refreshRisks) {
      riskItems.value = data.risks.items;
    }
    snapshot.value = {
      ...data,
      risks: {
        total: refreshRisks ? data.risks.total : snapshot.value.risks.total,
        items: riskItems.value
      }
    };
  } catch (e) {
    console.warn('加载空间看板失败', e);
    loadError.value = '实时数据暂不可用，请稍后重试。';
    snapshot.value = EMPTY_SNAPSHOT;
    if (refreshRisks) {
      riskItems.value = [];
    }
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void loadDashboard(true);
});

watch(statusFilter, () => {
  void loadDashboard(false);
});

watch(
  () => eventStore.currentEventId,
  () => {
    void loadDashboard(true);
  }
);
</script>

<template>
  <section class="space-dashboard de-enter">
    <div v-if="loadError" class="dashboard-alert">{{ loadError }}</div>
    <div class="dashboard-grid">
      <section class="dash-card graph-card">
        <header class="card-hd">
          <div class="card-hd-text">
            <h2 class="card-title">意图对话链</h2>
            <p class="card-hint">滚轮缩放 · 拖动画布平移 · 点击节点查看详情</p>
          </div>
        </header>
        <div class="graph-flow-host" :style="{ height: `${graphViewportHeight}px` }">
          <WorkflowGraph
            :steps="eventStore.currentDetail.workflow"
            :workflow-edges="eventStore.currentDetail.workflowEdges"
            :focus-on-mount="true"
            @viewport-height="onGraphViewportHeight"
          />
        </div>
      </section>

      <div class="dashboard-overview">
        <DigitalWorkerStatus
          class="dash-card worker-card"
          v-model="statusFilter"
          :rows="snapshot.workers.rows"
          :total="snapshot.workers.total"
          :loading="loading"
          :filters="filterOptions"
          fixed-height
        />
        <ResponseTimeChart
          class="dash-card metrics-response"
          :show-filter="false"
          :buckets="snapshot.responseTime.buckets"
        />
      </div>

      <RiskMonitor
        class="dash-card metrics-risk"
        :items="riskItems"
        :assessments="eventStore.currentDetail.riskAssessments ?? []"
        :steps="eventStore.currentDetail.workflow"
      />
    </div>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.space-dashboard {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow: auto;
  @include scroll-panel;
  padding: var(--space-5) var(--space-6);
  background: transparent;
}

.dashboard-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: auto auto auto;
  grid-template-areas:
    'graph'
    'overview'
    'risk';
  gap: var(--space-4);
  align-items: start;
  width: 100%;
}

.graph-card {
  grid-area: graph;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.card-hint {
  margin: 0;
  font-size: 12px;
  font-weight: 400;
  line-height: 1.4;
  color: var(--color-text-muted);
}

.graph-card.dash-card {
  padding: 10px 12px;
}

.graph-card .card-hd {
  margin-bottom: 6px;
}

.graph-flow-host {
  flex: 0 0 auto;
  width: 100%;
  min-height: 0;
}

.dashboard-overview {
  grid-area: overview;
  display: grid;
  grid-template-columns: minmax(560px, 1.6fr) minmax(320px, 0.86fr);
  gap: var(--space-4);
  align-items: stretch;
  min-width: 0;
}

.metrics-risk,
.metrics-response {
  min-width: 0;
}

.metrics-risk {
  grid-area: risk;
}

.metrics-response {
  height: 360px;
  max-height: 360px;
}

.dash-card:not(.graph-card) {
  padding: var(--space-3) var(--space-4);
}

.dash-card:not(.graph-card) .card-hd {
  margin-bottom: var(--space-3);
}

@media (max-width: 1060px) {
  .dashboard-overview {
    grid-template-columns: minmax(0, 1fr);
  }

  .metrics-response {
    height: auto;
    max-height: none;
  }
}
</style>
