<script setup lang="ts">
import { ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { ApiError } from '@/api/client';
import * as dataSourcesApi from '@/api/dataSources';

defineProps<{
  modelValue: string;
}>();

const emit = defineEmits<{
  'update:modelValue': [id: string];
  selected: [source: dataSourcesApi.DeDataSourceSummary | null];
}>();

const router = useRouter();
const popoverVisible = ref(false);
const loading = ref(false);
const sources = ref<dataSourcesApi.DeDataSourceSummary[]>([]);

async function loadSources(silent = false) {
  if (!silent) loading.value = true;
  try {
    sources.value = await dataSourcesApi.listDataSources();
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '加载失败';
    ElMessage.error(msg);
    if (!silent) sources.value = [];
  } finally {
    if (!silent) loading.value = false;
  }
}

watch(popoverVisible, (open) => {
  if (open) void loadSources(sources.value.length > 0);
});

function pick(source: dataSourcesApi.DeDataSourceSummary) {
  emit('update:modelValue', source.id);
  emit('selected', source);
  popoverVisible.value = false;
}

function goCreate() {
  popoverVisible.value = false;
  void router.push({ name: 'DataSourceNew', query: { from: 'task-guide' } });
}

function goDetail(source: dataSourcesApi.DeDataSourceSummary, event: MouseEvent) {
  event.stopPropagation();
  popoverVisible.value = false;
  void router.push({ name: 'DataSourceDetail', params: { id: source.id } });
}
</script>

<template>
  <el-popover
    v-model:visible="popoverVisible"
    placement="top-start"
    :width="320"
    trigger="click"
    popper-class="data-source-popover"
  >
    <template #reference>
      <slot name="trigger" />
    </template>
    <div v-loading="loading" class="picker">
      <p class="picker-title">选择业务数据库</p>
      <ul v-if="sources.length" class="picker-list">
        <li v-for="item in sources" :key="item.id" class="picker-row">
          <button type="button" class="picker-item" @click="pick(item)">
            <span class="picker-item-main">
              <span class="picker-item-name">{{ item.name }}</span>
              <span class="picker-item-sub">{{ item.tableCount }} 张表</span>
            </span>
          </button>
          <button
            type="button"
            class="picker-item-schema"
            @click="goDetail(item, $event)"
          >
            查看结构
          </button>
        </li>
      </ul>
      <p v-else class="picker-empty">暂无业务数据库</p>
      <button type="button" class="picker-create" @click="goCreate">
        新建业务数据库
      </button>
    </div>
  </el-popover>
</template>

<style scoped lang="scss">
.picker-title {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.picker-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 240px;
  overflow-y: auto;
}

.picker-row {
  display: flex;
  align-items: center;
  gap: 4px;
  border-radius: 6px;

  &:hover {
    background: var(--el-fill-color-light);
  }
}

.picker-item {
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 0;
  padding: 8px 10px;
  border: none;
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
  text-align: left;
  font-size: 13px;

  &:hover {
    background: transparent;
  }
}

.picker-item-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.picker-item-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--el-text-color-primary);
}

.picker-item-sub {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.picker-item-schema {
  flex-shrink: 0;
  margin-right: 6px;
  padding: 2px 6px;
  border: none;
  border-radius: 4px;
  background: transparent;
  font-size: 11px;
  color: var(--el-color-primary);
  cursor: pointer;

  &:hover {
    background: var(--el-color-primary-light-9);
  }
}

.picker-empty {
  margin: 0 0 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.picker-create {
  width: 100%;
  margin-top: 8px;
  padding: 8px;
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
  font-size: 13px;
  color: var(--el-color-primary);

  &:hover {
    border-color: var(--el-color-primary);
  }
}
</style>
