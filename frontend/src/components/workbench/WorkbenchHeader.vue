<script setup lang="ts">
import { nextTick, ref, watch } from 'vue';
import { ElMessage } from 'element-plus';
import SidebarBrand from '@/components/shared/SidebarBrand.vue';
import SidebarToggleButton from '@/components/shared/SidebarToggleButton.vue';
import WorkbenchModeSwitch from '@/components/workbench/WorkbenchModeSwitch.vue';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { useWorkbenchUiStore } from '@/store/workbenchUi';
import { autoProceedLabel } from '@/utils/autoProceed';
import { riskMonitorModeLabel } from '@/utils/riskMonitorMode';

const eventStore = useWorkbenchEventStore();
const ui = useWorkbenchUiStore();

const editingTitle = ref(false);
const draftTitle = ref('');
const titleInputRef = ref<HTMLInputElement | null>(null);
const renaming = ref(false);
const savedTitleOnEdit = ref('');

watch(
  () => eventStore.currentEvent?.title,
  (title) => {
    if (!editingTitle.value && title) {
      draftTitle.value = title;
    }
  },
  { immediate: true }
);

function startTitleEdit() {
  if (renaming.value || !eventStore.currentEvent) return;
  savedTitleOnEdit.value = eventStore.currentEvent.title;
  draftTitle.value = savedTitleOnEdit.value;
  editingTitle.value = true;
  void nextTick(() => titleInputRef.value?.focus());
}

function cancelTitleEdit() {
  draftTitle.value = savedTitleOnEdit.value;
  editingTitle.value = false;
}

async function commitTitleEdit() {
  if (!editingTitle.value || renaming.value || !eventStore.currentEvent) return;

  const normalized = draftTitle.value.trim();
  if (!normalized) {
    ElMessage.warning('标题不能为空');
    draftTitle.value = savedTitleOnEdit.value;
    editingTitle.value = false;
    return;
  }

  if (normalized === savedTitleOnEdit.value) {
    editingTitle.value = false;
    return;
  }

  renaming.value = true;
  try {
    const ok = await eventStore.renameEvent(eventStore.currentEvent.id, normalized);
    if (ok) {
      editingTitle.value = false;
    }
  } catch {
    ElMessage.error('重命名失败，请稍后重试');
    draftTitle.value = savedTitleOnEdit.value;
    editingTitle.value = false;
  } finally {
    renaming.value = false;
  }
}

function onTitleKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter') {
    event.preventDefault();
    void commitTitleEdit();
  } else if (event.key === 'Escape') {
    event.preventDefault();
    cancelTitleEdit();
  }
}
</script>

<template>
  <header class="workbench-header de-header-bar">
    <div class="workbench-header__left">
      <div
        class="title-row"
        :class="{ 'title-row--collapsed-sidebar': ui.sidebarCollapsed }"
      >
        <template v-if="ui.sidebarCollapsed">
          <SidebarBrand compact />
          <SidebarToggleButton mode="expand" />
        </template>
        <h1 v-if="eventStore.currentEvent" class="title">
          <span class="title-content" :class="{ 'title-content--editing': editingTitle }">
            <button
              v-if="!editingTitle"
              type="button"
              class="title-text"
              title="点击重命名"
              :disabled="renaming"
              @click="startTitleEdit"
            >
              {{ eventStore.currentEvent.title }}
            </button>
            <input
              v-else
              ref="titleInputRef"
              v-model="draftTitle"
              class="title-input"
              type="text"
              maxlength="80"
              :disabled="renaming"
              @keydown="onTitleKeydown"
              @blur="commitTitleEdit"
            />
          </span>
          <span class="status-tag">{{ eventStore.currentEvent.statusLabel }}</span>
        </h1>
      </div>
      <div v-if="eventStore.currentEvent" class="meta">
        <span>事件 ID：{{ eventStore.currentEvent.id }}</span>
        <span class="dot">·</span>
        <span>创建时间：{{ eventStore.currentEvent.createdAt }}</span>
        <span class="dot">·</span>
        <span>
          风险监控智能体：{{ riskMonitorModeLabel(eventStore.currentEvent.riskMonitorMode) }}
        </span>
        <span class="dot">·</span>
        <span>
          自动推进：{{ autoProceedLabel(eventStore.currentEvent.autoProceedEnabled) }}
        </span>
      </div>
    </div>
    <WorkbenchModeSwitch class="workbench-header__switch" />
  </header>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

$title-line-height: 28px;

.workbench-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-4) var(--space-5);
}

.workbench-header__left {
  min-width: 0;
  flex: 1;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: $title-line-height;
}

.title-row--collapsed-sidebar {
  gap: 8px;

  .title {
    flex: 1;
    min-width: 0;
  }
}

.title {
  margin: 0;
  font-family: var(--font-display);
  font-size: var(--de-font-lg);
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: $title-line-height;
  min-height: $title-line-height;
  max-width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.title-content {
  display: inline;
  max-width: 100%;
}

.title-content--editing {
  display: inline-block;
  width: 480px;
  max-width: 100%;
  vertical-align: baseline;
}

.title-text,
.title-input {
  margin: 0;
  padding: 0;
  border: none;
  background: transparent;
  font: inherit;
  color: inherit;
  line-height: $title-line-height;
  height: $title-line-height;
  vertical-align: baseline;
}

.title-text {
  display: inline;
  max-width: 100%;
  cursor: text;
  border-radius: var(--de-radius-md);
  box-decoration-break: clone;
  -webkit-box-decoration-break: clone;
  padding: 0 2px;

  &:hover:not(:disabled) {
    background: var(--color-bg-elevated);
  }

  &:disabled {
    cursor: wait;
    opacity: 0.7;
  }
}

.title-input {
  display: block;
  width: 100%;
  padding: 0 6px;
  border-radius: var(--de-radius-md);
  border: 1px solid var(--de-primary);
  background: var(--color-bg-elevated);
  outline: none;
  box-sizing: border-box;

  &:focus {
    box-shadow: 0 0 0 2px rgb(31 111 255 / 0.15);
  }

  &:disabled {
    cursor: wait;
    opacity: 0.7;
  }
}

.status-tag {
  @include status-pill('active');
  margin-left: var(--space-3);
  vertical-align: middle;
}

.meta {
  margin-top: var(--space-2);
  font-size: var(--de-font-sm);
  color: var(--color-text-secondary);
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.dot {
  color: var(--color-border-strong);
}

.workbench-header__switch {
  flex-shrink: 0;
  margin-top: 2px;
}
</style>
