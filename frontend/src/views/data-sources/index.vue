<script setup lang="ts">
import { ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { Coin, Plus } from '@element-plus/icons-vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import { ApiError } from '@/api/client';
import * as dataSourcesApi from '@/api/dataSources';
import { useWorkbenchCapabilities } from '@/composables/useWorkbenchCapabilities';
import SidebarBrand from '@/components/shared/SidebarBrand.vue';
import SidebarToggleButton from '@/components/shared/SidebarToggleButton.vue';
import { useWorkbenchUiStore } from '@/store/workbenchUi';
import {
  dataSourceStatusLabel,
  dataSourceStatusTone
} from '@/utils/dataSourceStatus';

const router = useRouter();
const ui = useWorkbenchUiStore();
const { businessDataEnabled, loading: capsLoading } = useWorkbenchCapabilities();
const loading = ref(false);
const sources = ref<dataSourcesApi.DeDataSourceSummary[]>([]);

async function loadSources() {
  if (!businessDataEnabled.value) return;
  loading.value = true;
  try {
    sources.value = await dataSourcesApi.listDataSources();
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '加载失败';
    ElMessage.error(msg);
    sources.value = [];
  } finally {
    loading.value = false;
  }
}

watch(businessDataEnabled, (enabled) => {
  if (enabled) void loadSources();
});

function goNew() {
  void router.push({ name: 'DataSourceNew' });
}

function goDetail(id: string) {
  void router.push({ name: 'DataSourceDetail', params: { id } });
}

async function onDelete(row: dataSourcesApi.DeDataSourceSummary) {
  try {
    const impact = await dataSourcesApi.getDataSourceDeleteImpact(row.id);
    const bound = impact.boundEventCount;
    const boundHint =
      bound > 0 ? `当前有 ${bound} 个任务仍绑定此库，删除后这些任务将无法写库。` : '';
    await ElMessageBox.confirm(
      `删除后，「${row.name}」将从列表中移除且无法恢复绑定。${boundHint}确定继续吗？`,
      '删除业务数据库',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger'
      }
    );
    await dataSourcesApi.deleteDataSource(row.id);
    ElMessage.success('业务数据库已删除');
    await loadSources();
  } catch (e) {
    if (e === 'cancel' || e === 'close') return;
    const msg = e instanceof ApiError ? e.message : '删除失败，请稍后重试';
    ElMessage.error(msg);
  }
}
</script>

<template>
  <section class="data-sources-page de-col-full de-page-atmosphere de-enter">
    <div class="data-sources-page__scroll">
      <header class="page-header">
        <div class="page-header__meta">
          <div class="page-header__meta-main">
            <div v-if="ui.sidebarCollapsed" class="page-header__brand-row">
              <SidebarBrand compact />
              <SidebarToggleButton mode="expand" />
            </div>
            <div v-else class="page-header__icon" aria-hidden="true">
              <el-icon :size="20"><Coin /></el-icon>
            </div>
            <div class="page-header__text-block">
              <h1
                class="page-title"
                :class="{ 'page-title--collapsed-sidebar': ui.sidebarCollapsed }"
              >
                业务数据库
              </h1>
              <p class="page-subtitle">
                管理自定义 Schema 数据源，供任务引导绑定与 Agent 写库
              </p>
            </div>
          </div>
        </div>
        <el-button
          v-if="businessDataEnabled"
          type="primary"
          :icon="Plus"
          @click="goNew"
        >
          新建
        </el-button>
      </header>

      <div v-if="capsLoading" v-loading="true" class="page-loading" />

      <el-empty
        v-else-if="!businessDataEnabled"
        description="业务数据库功能未启用"
        class="page-empty"
      >
        <p class="empty-hint">
          请配置 <code>DATABASE_URL</code> 并执行工作台库迁移
          <code>alembic upgrade head</code>（含 revision 018 workbench_schema_records）。
        </p>
      </el-empty>

      <div v-else v-loading="loading" class="page-body">
        <div v-if="sources.length" class="table-panel">
          <el-table
            :data="sources"
            class="sources-table"
            @row-click="(row: dataSourcesApi.DeDataSourceSummary) => goDetail(row.id)"
          >
            <el-table-column prop="name" label="名称" min-width="160" show-overflow-tooltip />
            <el-table-column prop="description" label="说明" min-width="200" show-overflow-tooltip />
            <el-table-column label="表数量" width="108" align="center">
              <template #default="{ row }">
                <span class="count-badge">{{ row.tableCount }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="108" align="center">
              <template #default="{ row }">
                <span
                  class="status-pill"
                  :class="`status-pill--${dataSourceStatusTone(row.status)}`"
                >
                  {{ dataSourceStatusLabel(row.status) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="168" align="center" fixed="right">
              <template #default="{ row }">
                <div class="row-actions">
                  <el-button type="primary" link @click.stop="goDetail(row.id)">
                    查看结构
                  </el-button>
                  <el-button type="danger" link @click.stop="onDelete(row)">
                    删除
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <el-empty v-else description="暂无业务数据库" class="page-empty">
          <el-button type="primary" :icon="Plus" @click="goNew">创建第一个业务库</el-button>
        </el-empty>
      </div>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;
@use '@/styles/data-sources-page' as ds;

.data-sources-page {
  @include ds.ds-page-shell;
}

.data-sources-page__scroll {
  @include ds.ds-page-scroll;
}

.page-header {
  @include ds.ds-page-header;
}

.page-header__meta {
  @include ds.ds-page-header-meta;
}

.page-header__meta-main {
  @include ds.ds-page-header-meta-main;
}

.page-header__brand-row {
  @include ds.ds-page-header-brand-row;
}

.page-header__text-block {
  @include ds.ds-page-header-text-block;
}

.page-header__icon {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  border-radius: var(--de-radius-md);
  color: var(--de-primary);
  background: var(--de-primary-soft);
  border: 1px solid var(--de-primary-border);
}

.page-title {
  @include ds.ds-page-title;

  &--collapsed-sidebar {
    @include ds.ds-page-title-collapsed;
  }
}

.page-subtitle {
  @include ds.ds-page-subtitle;
}

.page-loading {
  min-height: 200px;
}

.page-body {
  flex: 1;
  min-height: 200px;
}

.page-empty {
  margin-top: var(--de-space-8);
}

.empty-hint {
  @include ds.ds-empty-hint;
}

.table-panel {
  @include ds.ds-table-panel;
}

.row-actions {
  display: inline-flex;
  align-items: center;
  gap: var(--de-space-2);
}

.count-badge {
  @include ds.ds-count-badge;
}

.status-pill {
  @include ds.ds-status-pill('neutral');

  &--done {
    @include status-pill('done');
  }

  &--info {
    @include status-pill('info');
  }

  &--failed {
    @include status-pill('failed');
  }
}
</style>
