<script setup lang="ts">
import { computed } from 'vue';
import type { DeDigitalWorkerRow } from '@/types/dashboard';

const props = defineProps<{
  rows: DeDigitalWorkerRow[];
  total: number;
  loading?: boolean;
  filters?: string[];
  modelValue?: string;
  fixedHeight?: boolean;
}>();

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void;
}>();

const statusFilter = computed({
  get: () => props.modelValue ?? '全部',
  set: (value: string) => emit('update:modelValue', value)
});

const showFilter = computed(() => (props.filters?.length ?? 0) > 0);

function statusDotClass(status: DeDigitalWorkerRow['status']) {
  return `dot-${status}`;
}

</script>

<template>
  <section class="dash-card worker-card" :class="{ 'worker-card--fixed': fixedHeight }">
    <header class="card-hd">
      <h2 class="card-title">数字员工状态</h2>
      <el-select
        v-if="showFilter"
        v-model="statusFilter"
        class="worker-filter"
        size="small"
      >
        <el-option v-for="item in filters" :key="item" :label="item" :value="item" />
      </el-select>
    </header>

    <div class="table-wrap">
      <div v-if="loading" class="empty-state">正在加载数字员工状态...</div>
      <table v-else-if="rows.length" class="worker-table">
        <thead>
          <tr>
            <th>数字员工</th>
            <th>角色</th>
            <th>状态</th>
            <th>当前任务</th>
            <th>任务进度</th>
            <th>响应时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.id">
            <td>
              <div class="worker-cell">
                <span class="worker-avatar" aria-hidden="true">🤖</span>
                <span class="worker-name">{{ row.name }}</span>
              </div>
            </td>
            <td class="muted">{{ row.role }}</td>
            <td>
              <span class="status-pill">
                <span class="status-dot" :class="statusDotClass(row.status)" />
                {{ row.statusLabel }}
              </span>
            </td>
            <td class="task-cell">{{ row.currentTask }}</td>
            <td>
              <template v-if="row.progress != null">
                <div class="progress-cell">
                  <div class="progress-track">
                    <div class="progress-fill" :style="{ width: `${row.progress}%` }" />
                  </div>
                  <span class="progress-pct">{{ row.progress }}%</span>
                </div>
              </template>
              <span v-else class="muted">—</span>
            </td>
            <td class="muted">{{ row.responseTime }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty-state">暂无数字员工状态数据</div>
    </div>

    <footer class="card-ft">
      <button type="button" class="link-action">查看全部数字员工 -&gt;</button>
    </footer>
  </section>
</template>

<style scoped lang="scss">
.worker-card {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.worker-card--fixed {
  height: 360px;
  max-height: 360px;

  .table-wrap {
    flex: 1;
    min-height: 0;
    overflow: auto;
  }

  .empty-state {
    min-height: 0;
    flex: 1;
  }

  .card-ft {
    flex-shrink: 0;
  }
}

.worker-filter {
  width: 96px;
  flex-shrink: 0;

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--color-border) inset;
  }
}

.table-wrap {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.empty-state {
  min-height: 140px;
  display: grid;
  place-items: center;
  color: var(--color-text-muted);
  font-size: 13px;
}

.worker-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;

  thead th {
    position: sticky;
    top: 0;
    z-index: 1;
    padding: 10px 12px;
    text-align: left;
    font-weight: 600;
    color: var(--color-text-secondary);
    background: var(--color-surface-1);
    border-bottom: 1px solid var(--color-border);
    white-space: nowrap;
  }

  td {
    padding: 14px 12px;
    border-bottom: 1px solid var(--color-border);
    vertical-align: middle;
  }

  tbody tr:last-child td {
    border-bottom: none;
  }
}

.worker-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.worker-avatar {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: var(--color-primary-soft);
  font-size: 14px;
}

.worker-name {
  font-weight: 600;
  color: var(--color-text);
  white-space: nowrap;
}

.muted {
  color: var(--color-text-secondary);
}

.task-cell {
  max-width: 180px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;

  &.dot-running {
    background: var(--de-primary);
  }

  &.dot-online {
    background: var(--de-success);
  }

  &.dot-offline {
    background: var(--color-text-muted);
  }
}

.progress-cell {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 120px;
}

.progress-track {
  flex: 1;
  height: 6px;
  border-radius: 3px;
  background: var(--color-surface-2);
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 3px;
  background: var(--color-primary);
}

.progress-pct {
  font-size: 12px;
  color: var(--color-text-secondary);
  min-width: 32px;
}

.card-ft {
  margin-top: 12px;
  padding-top: 4px;
}

.link-action {
  border: none;
  background: none;
  padding: 0;
  font-size: 13px;
  color: var(--color-primary);
  cursor: pointer;
  white-space: nowrap;

  &:hover {
    color: var(--color-primary-hover);
  }
}
</style>
