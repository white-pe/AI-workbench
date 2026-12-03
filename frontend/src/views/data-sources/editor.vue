<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ArrowLeft, Plus } from '@element-plus/icons-vue';
import { ElMessage } from 'element-plus';
import { ApiError } from '@/api/client';
import * as dataSourcesApi from '@/api/dataSources';
import SchemaPanel from '@/components/data-sources/SchemaPanel.vue';
import SidebarBrand from '@/components/shared/SidebarBrand.vue';
import SidebarToggleButton from '@/components/shared/SidebarToggleButton.vue';
import { useDataSourceCreate } from '@/composables/useDataSourceCreate';
import { useWorkbenchCapabilities } from '@/composables/useWorkbenchCapabilities';
import { useWorkbenchUiStore } from '@/store/workbenchUi';
import {
  dataSourceStatusLabel,
  dataSourceStatusTone
} from '@/utils/dataSourceStatus';

const route = useRoute();
const router = useRouter();
const ui = useWorkbenchUiStore();
const { businessDataEnabled, loading: capsLoading } = useWorkbenchCapabilities();
const { name, description, schema, submitting, resetForm, submitCreate } = useDataSourceCreate();

const loading = ref(false);
const summary = ref<dataSourcesApi.DeDataSourceSummary | null>(null);
const viewSchema = ref<dataSourcesApi.DeDataSourceSchemaView | null>(null);
const schemaPanelRef = ref<InstanceType<typeof SchemaPanel> | null>(null);

const isCreateMode = computed(() => route.name === 'DataSourceNew');

const dataSourceId = computed(() =>
  typeof route.params.id === 'string' ? route.params.id : ''
);

const schemaHint = computed(() =>
  isCreateMode.value
    ? '至少保留一张表与一个字段；表 key 与字段 key 创建后不可更改。'
    : 'Schema 创建后不可修改。'
);

const fromTaskGuide = () => route.query.from === 'task-guide';

async function loadDetail() {
  const id = dataSourceId.value;
  if (!id || !businessDataEnabled.value || isCreateMode.value) return;
  loading.value = true;
  summary.value = null;
  viewSchema.value = null;
  try {
    const [loadedSummary, loadedSchema] = await Promise.all([
      dataSourcesApi.getDataSource(id),
      dataSourcesApi.getDataSourceSchema(id)
    ]);
    summary.value = loadedSummary;
    viewSchema.value = loadedSchema;
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '加载失败';
    ElMessage.error(msg);
    await router.replace({ name: 'DataSources' });
  } finally {
    loading.value = false;
  }
}

watch(
  () => [route.name, dataSourceId.value, businessDataEnabled.value] as const,
  ([routeName, id, enabled]) => {
    if (!enabled) return;
    if (routeName === 'DataSourceNew') {
      resetForm();
      summary.value = null;
      viewSchema.value = null;
      return;
    }
    if (routeName === 'DataSourceDetail' && id) {
      void loadDetail();
    }
  },
  { immediate: true }
);

function goBack() {
  void router.push({ name: 'DataSources' });
}

async function onCancel() {
  if (fromTaskGuide()) {
    await router.push({ name: 'TaskGuide' });
    return;
  }
  goBack();
}

async function onSubmit() {
  const created = await submitCreate();
  if (!created) return;
  if (fromTaskGuide()) {
    await router.replace({
      name: 'TaskGuide',
      query: { pickDataSourceId: created.id }
    });
  } else {
    await router.replace({ name: 'DataSourceDetail', params: { id: created.id } });
  }
}

function onAddTable() {
  schemaPanelRef.value?.addTable();
}
</script>

<template>
  <section class="data-source-editor de-col-full de-page-atmosphere de-enter">
    <div
      class="data-source-editor__scroll"
      :class="{ 'data-source-editor__scroll--with-footer': isCreateMode && businessDataEnabled && !capsLoading }"
    >
      <header class="page-header">
        <div class="page-header__meta">
          <div class="page-header__meta-main">
            <div v-if="ui.sidebarCollapsed" class="page-header__brand-row">
              <SidebarBrand compact />
              <SidebarToggleButton mode="expand" />
            </div>
            <div class="page-header__text-block">
              <button
                v-if="!isCreateMode"
                type="button"
                class="back-link"
                @click="goBack"
              >
                <el-icon aria-hidden="true"><ArrowLeft /></el-icon>
                返回列表
              </button>
              <h1
                class="page-title"
                :class="{ 'page-title--collapsed-sidebar': ui.sidebarCollapsed }"
              >
                {{ isCreateMode ? '新建业务数据库' : '业务数据库详情' }}
              </h1>
              <p v-if="isCreateMode" class="page-subtitle">
                定义名称与表结构；创建后结构不可修改，如需调整请新建数据源。
              </p>
            </div>
          </div>
        </div>
      </header>

      <div
        v-if="capsLoading || (!isCreateMode && loading)"
        v-loading="true"
        class="page-loading"
      />

      <el-empty
        v-else-if="!businessDataEnabled"
        description="业务数据库功能未启用"
        class="page-empty"
      >
        <p class="empty-hint">
          请配置 <code>DATABASE_URL</code> 并执行
          <code>alembic upgrade head</code>（含 018）。
        </p>
      </el-empty>

      <div
        v-else-if="isCreateMode || (summary && viewSchema)"
        class="editor-content"
      >
        <section class="content-section">
          <h2 class="section-title">基本信息</h2>
          <div class="section-card">
            <dl class="info-dl" aria-label="数据源基本信息">
              <template v-if="isCreateMode">
                <div class="info-row">
                  <dt>名称<span class="required-mark" aria-hidden="true">*</span></dt>
                  <dd>
                    <el-input
                      v-model="name"
                      maxlength="128"
                      placeholder="例如：我的业务库"
                    />
                  </dd>
                </div>
                <div class="info-row info-row--top">
                  <dt>说明</dt>
                  <dd>
                    <el-input
                      v-model="description"
                      type="textarea"
                      :rows="2"
                      maxlength="500"
                      placeholder="可选"
                    />
                  </dd>
                </div>
              </template>

              <template v-else>
                <div class="info-row">
                  <dt>名称</dt>
                  <dd class="info-value">{{ summary!.name }}</dd>
                </div>
                <div class="info-row info-row--top">
                  <dt>说明</dt>
                  <dd class="info-value info-value--muted">
                    {{ summary!.description?.trim() || '—' }}
                  </dd>
                </div>
                <div class="info-row">
                  <dt>表数量</dt>
                  <dd>
                    <span class="count-badge">{{ summary!.tableCount }}</span>
                    <span class="info-suffix">张表</span>
                  </dd>
                </div>
                <div class="info-row">
                  <dt>状态</dt>
                  <dd>
                    <span
                      class="status-pill"
                      :class="`status-pill--${dataSourceStatusTone(summary!.status)}`"
                    >
                      {{ dataSourceStatusLabel(summary!.status) }}
                    </span>
                  </dd>
                </div>
                <div class="info-row">
                  <dt>ID</dt>
                  <dd class="info-value info-value--mono">{{ summary!.id }}</dd>
                </div>
              </template>
            </dl>
          </div>
        </section>

        <section class="content-section">
          <div class="section-heading">
            <div class="section-heading__text">
              <div class="section-heading__main">
                <h2 class="section-title">表结构</h2>
                <p class="section-hint">{{ schemaHint }}</p>
              </div>
              <el-button
                v-if="isCreateMode"
                type="primary"
                link
                :icon="Plus"
                class="schema-action-btn schema-action-btn--prominent"
                @click="onAddTable"
              >
                添加表
              </el-button>
            </div>
          </div>
          <SchemaPanel
            v-if="isCreateMode"
            ref="schemaPanelRef"
            v-model="schema"
          />
          <SchemaPanel
            v-else
            v-model="viewSchema!"
            readonly
          />
        </section>
      </div>
    </div>

    <footer v-if="isCreateMode && businessDataEnabled && !capsLoading" class="form-footer">
      <el-button @click="onCancel">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="onSubmit">创建</el-button>
    </footer>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;
@use '@/styles/data-sources-page' as ds;

.data-source-editor {
  @include ds.ds-page-shell;
}

.data-source-editor__scroll {
  @include ds.ds-page-scroll;

  &--with-footer {
    padding-bottom: var(--de-space-4);
  }
}

.page-header {
  @include ds.ds-page-header;
  margin-bottom: var(--de-space-5);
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

.back-link {
  @include ds.ds-back-link;
}

.page-title {
  @include ds.ds-page-title;

  &--collapsed-sidebar {
    @include ds.ds-page-title-collapsed;
  }
}

.page-subtitle {
  @include ds.ds-page-subtitle;
  margin-top: var(--de-space-1);
}

.page-loading {
  min-height: 200px;
}

.page-empty {
  margin-top: var(--de-space-8);
}

.empty-hint {
  @include ds.ds-empty-hint;
}

.editor-content {
  display: flex;
  flex-direction: column;
  gap: var(--de-space-2);
}

.content-section {
  margin-bottom: var(--de-space-6);
  max-width: 840px;
}

.section-title {
  @include ds.ds-section-title;
}

.section-heading {
  @include ds.ds-section-heading;
}

.section-heading__text {
  @include ds.ds-section-heading__text;
}

.section-heading__main {
  @include ds.ds-section-heading__main;
}

.schema-action-btn {
  @include ds.ds-schema-action-btn;

  &--prominent {
    @include ds.ds-schema-action-btn--prominent;
  }
}

.section-hint {
  @include ds.ds-section-hint;
}

.section-card {
  @include ds.ds-section-card;
}

.info-dl {
  @include ds.ds-info-dl;
}

.info-row {
  @include ds.ds-info-row;
}

.required-mark {
  margin-left: 2px;
  color: var(--de-danger);
}

.info-value {
  @include ds.ds-info-value;

  &--muted {
    @include ds.ds-info-value-muted;
  }

  &--mono {
    font-family: var(--de-font-mono);
    font-size: var(--de-font-xs);
    word-break: break-all;
    color: var(--de-text-secondary);
  }
}

.info-suffix {
  font-size: var(--de-font-sm);
  color: var(--de-text-secondary);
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

.form-footer {
  @include ds.ds-sticky-footer;
}
</style>
