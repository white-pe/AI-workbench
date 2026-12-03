<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import { Delete, Plus } from '@element-plus/icons-vue';
import type { DeDataSourceSchemaCreate } from '@/api/dataSources';
import {
  SCHEMA_FIELD_TYPES,
  createEmptyField,
  createEmptyTable,
  formatEnumValuesInput,
  parseEnumValuesInput
} from '@/utils/schemaDesigner';

withDefaults(
  defineProps<{
    readonly?: boolean;
  }>(),
  { readonly: false }
);

const schema = defineModel<DeDataSourceSchemaCreate>({ required: true });

const panelRef = ref<HTMLElement | null>(null);
const activeTableTab = ref('0');

const tables = computed({
  get: () => schema.value.tables,
  set: (value) => {
    schema.value = { tables: value };
  }
});

const fieldTypeLabels = computed(
  () =>
    Object.fromEntries(SCHEMA_FIELD_TYPES.map((item) => [item.value, item.label])) as Record<
      string,
      string
    >
);

watch(
  () => tables.value.length,
  (length) => {
    if (!length) {
      activeTableTab.value = '0';
      return;
    }
    const index = Number(activeTableTab.value);
    if (Number.isNaN(index) || index >= length || index < 0) {
      activeTableTab.value = String(Math.max(0, length - 1));
    }
  },
  { immediate: true }
);

function fieldTypeLabel(type: string): string {
  return fieldTypeLabels.value[type] ?? type;
}

function tableTabLabel(table: (typeof tables.value)[number], index: number): string {
  return table.displayName.trim() || `表 ${index + 1}`;
}

function tableTabKey(table: (typeof tables.value)[number]): string {
  return table.key.trim() || '未命名';
}

function addTable() {
  const newIndex = tables.value.length;
  tables.value = [...tables.value, createEmptyTable()];
  void focusActiveTableTab(newIndex);
}

async function focusActiveTableTab(newIndex?: number) {
  await nextTick();
  if (newIndex !== undefined) {
    activeTableTab.value = String(newIndex);
  }
  await nextTick();
  const panel = panelRef.value;
  if (!panel) return;

  panel.scrollIntoView({ behavior: 'smooth', block: 'start' });

  await nextTick();
  const activeItem = panel.querySelector<HTMLElement>('.el-tabs__item.is-active');
  activeItem?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'nearest' });
}

function removeTable(index: number) {
  if (tables.value.length <= 1) return;
  tables.value = tables.value.filter((_, i) => i !== index);
  const nextIndex = Math.min(index, tables.value.length - 1);
  activeTableTab.value = String(nextIndex);
}

function addField(tableIndex: number) {
  tables.value = tables.value.map((table, i) =>
    i === tableIndex ? { ...table, fields: [...table.fields, createEmptyField()] } : table
  );
}

function removeField(tableIndex: number, fieldIndex: number) {
  const table = tables.value[tableIndex];
  if (!table || table.fields.length <= 1) return;
  tables.value = tables.value.map((t, i) =>
    i === tableIndex
      ? { ...t, fields: t.fields.filter((_, fi) => fi !== fieldIndex) }
      : t
  );
}

function onEnumInput(tableIndex: number, fieldIndex: number, raw: string) {
  tables.value = tables.value.map((table, ti) => {
    if (ti !== tableIndex) return table;
    return {
      ...table,
      fields: table.fields.map((field, fi) =>
        fi === fieldIndex ? { ...field, enumValues: parseEnumValuesInput(raw) } : field
      )
    };
  });
}

defineExpose({ addTable });
</script>

<template>
  <div ref="panelRef" class="schema-panel">
    <el-tabs v-if="tables.length" v-model="activeTableTab" class="schema-panel__tabs">
      <el-tab-pane
        v-for="(table, tIdx) in tables"
        :key="tIdx"
        :name="String(tIdx)"
      >
        <template #label>
          <span class="tab-label">
            <span class="tab-label__name">{{ tableTabLabel(table, tIdx) }}</span>
            <code class="tab-label__key">{{ tableTabKey(table) }}</code>
          </span>
        </template>

        <div class="table-meta">
          <dl class="info-dl table-meta__dl" aria-label="表元信息">
            <div class="info-row">
              <dt>
                显示名称
                <span v-if="!readonly" class="required-mark" aria-hidden="true">*</span>
              </dt>
              <dd>
                <el-input
                  v-if="!readonly"
                  v-model="table.displayName"
                  placeholder="如 订单"
                  maxlength="64"
                />
                <span v-else class="info-value">{{ table.displayName }}</span>
              </dd>
            </div>
            <div class="info-row">
              <dt>
                表 key
                <span v-if="!readonly" class="required-mark" aria-hidden="true">*</span>
              </dt>
              <dd>
                <el-input
                  v-if="!readonly"
                  v-model="table.key"
                  placeholder="如 orders"
                  maxlength="64"
                />
                <code v-else class="info-value info-value--mono">{{ table.key }}</code>
              </dd>
            </div>
          </dl>
          <el-button
            v-if="!readonly && tables.length > 1"
            type="danger"
            link
            :icon="Delete"
            class="schema-action-btn"
            @click="removeTable(tIdx)"
          >
            删除表
          </el-button>
        </div>

        <div class="table-panel" :class="{ 'table-panel--readonly': readonly }">
          <el-table :data="table.fields" class="schema-fields-table">
            <el-table-column label="字段" min-width="140">
              <template #default="{ row }">
                <el-input
                  v-if="!readonly"
                  v-model="row.key"
                  placeholder="字段 key"
                  size="small"
                />
                <code v-else class="field-key">{{ row.key }}</code>
              </template>
            </el-table-column>
            <el-table-column label="类型" width="132">
              <template #default="{ row }">
                <el-select
                  v-if="!readonly"
                  v-model="row.type"
                  size="small"
                  class="field-type-select"
                >
                  <el-option
                    v-for="opt in SCHEMA_FIELD_TYPES"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </el-select>
                <span v-else class="field-type">{{ fieldTypeLabel(row.type) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="必填" width="88" align="center">
              <template #default="{ row }">
                <el-checkbox v-if="!readonly" v-model="row.required" />
                <span v-else-if="row.required" class="field-required">是</span>
                <span v-else class="field-not-required">否</span>
              </template>
            </el-table-column>
            <el-table-column label="描述" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">
                <el-input
                  v-if="!readonly"
                  v-model="row.description"
                  size="small"
                  placeholder="字段说明"
                  maxlength="128"
                  show-word-limit
                />
                <span v-else-if="row.description?.trim()" class="field-description">
                  {{ row.description }}
                </span>
                <span v-else class="field-optional">—</span>
              </template>
            </el-table-column>
            <el-table-column label="枚举取值" min-width="180" show-overflow-tooltip>
              <template #default="{ row, $index }">
                <el-input
                  v-if="!readonly && row.type === 'enum'"
                  :model-value="formatEnumValuesInput(row.enumValues)"
                  size="small"
                  placeholder="逗号分隔，如 draft,done"
                  @update:model-value="(raw: string) => onEnumInput(tIdx, $index, raw)"
                />
                <span
                  v-else-if="readonly && row.type === 'enum' && row.enumValues?.length"
                  class="field-enum"
                >
                  {{ row.enumValues.join(' / ') }}
                </span>
                <span v-else class="field-optional">—</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="72" align="center" fixed="right">
              <template #default="{ $index }">
                <el-button
                  v-if="!readonly && table.fields.length > 1"
                  type="danger"
                  link
                  :icon="Delete"
                  aria-label="删除字段"
                  @click="removeField(tIdx, $index)"
                />
                <span v-else class="field-optional">—</span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <el-button
          v-if="!readonly"
          type="primary"
          link
          :icon="Plus"
          class="schema-action-btn schema-action-btn--block"
          @click="addField(tIdx)"
        >
          添加字段
        </el-button>
      </el-tab-pane>
    </el-tabs>

    <el-empty v-else description="暂无表结构" :image-size="72" />
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;
@use '@/styles/data-sources-page' as ds;

.schema-panel {
  @include ds.ds-schema-panel-shell;
  scroll-margin-top: var(--de-space-4);
}

.schema-panel__tabs {
  @include ds.ds-schema-panel-tabs;
}

.tab-label {
  @include ds.ds-schema-tab-label;
}

.tab-label__name {
  @include ds.ds-schema-tab-name;
}

.tab-label__key {
  @include ds.ds-schema-tab-key;
}

.table-meta {
  @include ds.ds-schema-table-meta;
}

.table-meta__dl {
  flex: 1;
  min-width: 0;
}

.schema-action-btn {
  @include ds.ds-schema-action-btn;

  &--block {
    margin-top: var(--de-space-3);
  }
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

  &--mono {
    font-family: var(--de-font-mono);
    font-size: var(--de-font-xs);
    word-break: break-all;
    color: var(--de-text-secondary);
  }
}

.table-panel {
  @include ds.ds-table-panel;

  &--readonly {
    :deep(.el-table__row) {
      cursor: default;
    }
  }
}

.field-key {
  font-family: var(--de-font-mono);
  font-size: var(--de-font-sm);
  color: var(--de-text);
}

.field-type-select {
  width: 100%;
}

.field-type {
  @include status-pill('info');
  font-size: var(--de-font-xs);
}

.field-required {
  @include status-pill('pending');
  font-size: var(--de-font-xs);
}

.field-not-required {
  @include status-pill('neutral');
  font-size: var(--de-font-xs);
}

.field-optional {
  color: var(--de-text-muted);
}

.field-enum {
  font-size: var(--de-font-sm);
  color: var(--de-text-secondary);
}

.field-description {
  font-size: var(--de-font-sm);
  color: var(--de-text-secondary);
}
</style>
