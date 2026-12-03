<script setup lang="ts">
import type { DeDashboardWorkflowNodeStats } from '@/types/dashboard';

defineProps<{
  nodeStats: DeDashboardWorkflowNodeStats;
}>();
</script>

<template>
  <section class="node-rank-card" aria-labelledby="workflow-node-failures-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-node-failures-title" class="card-title">节点失败排行</h2>
      <p
        class="card-hint node-rank-hint"
        title="审计记录含节点标识与错误信息"
      >
        审计含节点与错误信息
      </p>
    </header>
    <div class="node-rank-card__body">
      <table v-if="nodeStats.topNodeFailures.length" class="rank-table">
        <thead>
          <tr>
            <th scope="col">节点</th>
            <th scope="col" class="rank-table__num">次数</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in nodeStats.topNodeFailures" :key="row.id">
            <td>{{ row.label }}</td>
            <td class="rank-table__num">{{ row.count }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="empty-hint">暂无节点失败记录</p>
    </div>
  </section>
</template>

<style scoped lang="scss">
.node-rank-card {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
  height: 100%;
}

.dashboard-panel-head {
  flex-shrink: 0;
}

.node-rank-hint {
  font-size: var(--de-font-xs);
  line-height: 1.35;
}

.node-rank-card__body {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.rank-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--de-font-sm);

  th,
  td {
    padding: 8px 10px;
    border-bottom: 1px solid var(--de-border);
    text-align: left;
  }

  th {
    color: var(--de-text-muted);
    font-weight: 600;
  }

  td:first-child {
    word-break: break-word;
  }

  &__num {
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
}

.empty-hint {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0;
  padding: var(--de-space-4) var(--de-space-2);
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
  text-align: center;
}
</style>
