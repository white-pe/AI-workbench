<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Bell, Coin, DataAnalysis, Plus } from '@element-plus/icons-vue';
import SidebarBrand from '@/components/shared/SidebarBrand.vue';
import SidebarToggleButton from '@/components/shared/SidebarToggleButton.vue';
import SidebarUserFooter from '@/components/shared/SidebarUserFooter.vue';
import SidebarConvRow from '@/components/layout/SidebarConvRow.vue';
import SidebarFolderSection from '@/components/layout/SidebarFolderSection.vue';
import SidebarMoveToFolderDialog from '@/components/layout/SidebarMoveToFolderDialog.vue';
import { useNotificationStore } from '@/store/notification';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import type { DeEventSummary } from '@/types/workbench';
import { useEventFolderStore } from '@/store/eventFolders';
import { useScrollBoundaryLock } from '@/utils/useScrollBoundaryLock';
import {
  activeDropZoneId,
  clearDropHighlight,
  createDropZoneHandlers,
  ensureSidebarDragEndListener,
  readDraggedEventId,
  resetSidebarDragState,
  sidebarDragPayload
} from '@/utils/sidebarDragDrop';
import { fetchBusinessDataEnabled } from '@/composables/useWorkbenchCapabilities';

const route = useRoute();
const router = useRouter();
const eventStore = useWorkbenchEventStore();
const folderStore = useEventFolderStore();
const notificationStore = useNotificationStore();
const openTaskMenuId = ref('');
const notifyDrawerVisible = ref(false);
const moveDialogVisible = ref(false);
const moveDialogEvent = ref<DeEventSummary | null>(null);
const sectionRef = ref<HTMLElement | null>(null);
const businessDataEnabled = ref(false);
useScrollBoundaryLock(sectionRef);

const inProgressDropHandlers = createDropZoneHandlers('in_progress');
const completedDropHandlers = createDropZoneHandlers('completed');

const isDraggingEvent = computed(() => sidebarDragPayload.value?.kind === 'event');

function onDropZoneDragOver(
  handlers: ReturnType<typeof createDropZoneHandlers>,
  event: DragEvent
) {
  if (!folderStore.foldersEnabled) return;
  handlers.onDragOver(event);
}

function onDropZoneDragLeave(
  handlers: ReturnType<typeof createDropZoneHandlers>,
  event: DragEvent
) {
  if (!folderStore.foldersEnabled) return;
  handlers.onDragLeave(event);
}

onMounted(() => {
  ensureSidebarDragEndListener();
  void fetchBusinessDataEnabled().then((enabled) => {
    businessDataEnabled.value = enabled;
  });
});

const activeId = computed(() => (typeof route.params.id === 'string' ? route.params.id : ''));

const isTaskGuide = computed(() => route.name === 'TaskGuide');
const isWorkbench = computed(() => route.name === 'Workbench');
const isDashboard = computed(() => route.name === 'Dashboard');
const isDataSources = computed(
  () =>
    route.name === 'DataSources' ||
    route.name === 'DataSourceNew' ||
    route.name === 'DataSourceDetail'
);
const unreadCount = computed(() => notificationStore.unreadCount);

function goEvent(id: string) {
  void router.push({ name: 'Workbench', params: { id } });
}

function onNewTask() {
  void router.push({ name: 'TaskGuide' });
}

function onOpenDashboard() {
  void router.push({ name: 'Dashboard' });
}

function onOpenDataSources() {
  void router.push({ name: 'DataSources' });
}

function setTaskMenuVisible(id: string, visible: boolean) {
  openTaskMenuId.value = visible ? id : '';
}

function closeTaskMenu() {
  openTaskMenuId.value = '';
}

function openNotifications() {
  notifyDrawerVisible.value = true;
}

async function onOpenNotification(eventId: string, notificationId: string) {
  await notificationStore.markRead(notificationId);
  notifyDrawerVisible.value = false;
  void goEvent(eventId);
}

function onRenameFromMenu(ev: DeEventSummary) {
  closeTaskMenu();
  void onRenameEvent(ev);
}

function onDeleteFromMenu(ev: DeEventSummary) {
  closeTaskMenu();
  void onDeleteEvent(ev);
}

function onMoveToFolderFromMenu(ev: DeEventSummary) {
  closeTaskMenu();
  moveDialogEvent.value = ev;
  moveDialogVisible.value = true;
}

async function onRenameEvent(ev: DeEventSummary) {
  try {
    const { value } = await ElMessageBox.prompt('请输入新的会话名称', '重命名', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: ev.title,
      inputPlaceholder: '请输入会话名称',
      inputValidator: (val: string) => {
        if (!val?.trim()) return '标题不能为空';
        if (val.trim().length > 80) return '标题不能超过 80 个字符';
        return true;
      }
    });
    if (!value) return;

    const ok = await eventStore.renameEvent(ev.id, value);
    if (ok) {
      ElMessage.success('会话已重命名');
    }
  } catch (error) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error('重命名失败，请稍后重试');
  }
}

async function onDeleteEvent(ev: DeEventSummary) {
  try {
    await ElMessageBox.confirm(
      `删除后，该任务对话及相关文件将无法恢复。确定删除「${ev.title}」吗？`,
      '删除任务对话',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger'
      }
    );

    const wasActive = isWorkbench.value && ev.id === activeId.value;
    const nextId = await eventStore.deleteEvent(ev.id);
    ElMessage.success('任务对话已删除');

    if (!wasActive) return;
    if (nextId) {
      void router.replace({ name: 'Workbench', params: { id: nextId } });
    } else {
      void router.replace({ name: 'TaskGuide' });
    }
  } catch (error) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error('删除失败，请稍后重试');
  }
}

async function onDropToRoot(event: DragEvent) {
  if (!folderStore.foldersEnabled) return;
  event.preventDefault();
  clearDropHighlight();
  const eventId = readDraggedEventId(event);
  if (!eventId || !folderStore.eventIdToFolderId[eventId]) return;
  resetSidebarDragState();
  await folderStore.moveEventToFolder(eventId, null);
}
</script>

<template>
  <aside class="sidebar">
    <header class="brand">
      <SidebarBrand />
      <SidebarToggleButton mode="collapse" />
    </header>

    <div class="section-hd">
      <span class="section-title">任务与会话</span>
      <button type="button" class="notify-btn" @click="openNotifications">
        <el-icon><Bell /></el-icon>
        <span v-if="unreadCount > 0" class="notify-pill">{{ unreadCount }}</span>
      </button>
    </div>

    <div class="sidebar-primary-actions">
      <el-button
        type="primary"
        class="btn-new"
        :class="{ 'btn-new--active': isTaskGuide }"
        @click="onNewTask"
      >
        <el-icon><Plus /></el-icon>
        <span>新建任务</span>
      </el-button>

      <el-button
        class="btn-dashboard"
        :class="{ 'btn-dashboard--active': isDashboard }"
        @click="onOpenDashboard"
      >
        <el-icon><DataAnalysis /></el-icon>
        <span>数据看板</span>
      </el-button>

      <el-button
        v-if="businessDataEnabled"
        class="btn-dashboard"
        :class="{ 'btn-dashboard--active': isDataSources }"
        @click="onOpenDataSources"
      >
        <el-icon><Coin /></el-icon>
        <span>业务数据库</span>
      </el-button>
    </div>

    <section
      ref="sectionRef"
      class="section"
      :class="{ 'section--dragging-event': isDraggingEvent }"
    >
      <SidebarFolderSection
        :active-id="activeId"
        :is-workbench="isWorkbench"
        :open-task-menu-id="openTaskMenuId"
        @select="goEvent"
        @rename="onRenameFromMenu"
        @move-to-folder="onMoveToFolderFromMenu"
        @delete="onDeleteFromMenu"
        @menu-visible="setTaskMenuVisible"
      />

      <div
        class="drop-group"
        :class="{ 'drop-group--active': activeDropZoneId === 'in_progress' }"
        @dragover="onDropZoneDragOver(inProgressDropHandlers, $event)"
        @dragleave="onDropZoneDragLeave(inProgressDropHandlers, $event)"
        @drop="onDropToRoot($event)"
      >
        <div class="group-label">进行中 ({{ eventStore.eventsInProgress.length }})</div>
        <ul class="conv-list">
          <SidebarConvRow
            v-for="ev in eventStore.eventsInProgress"
            :key="ev.id"
            :ev="ev"
            :active="isWorkbench && ev.id === activeId"
            :menu-open="openTaskMenuId === ev.id"
            :show-move-to-folder="folderStore.foldersEnabled"
            @select="goEvent"
            @rename="onRenameFromMenu"
            @move-to-folder="onMoveToFolderFromMenu"
            @delete="onDeleteFromMenu"
            @menu-visible="setTaskMenuVisible"
          />
        </ul>
      </div>

      <div
        class="drop-group"
        :class="{ 'drop-group--active': activeDropZoneId === 'completed' }"
        @dragover="onDropZoneDragOver(completedDropHandlers, $event)"
        @dragleave="onDropZoneDragLeave(completedDropHandlers, $event)"
        @drop="onDropToRoot($event)"
      >
        <div class="group-label completed">已完成 ({{ eventStore.eventsCompleted.length }})</div>
        <ul class="conv-list">
          <SidebarConvRow
            v-for="ev in eventStore.eventsCompleted"
            :key="ev.id"
            :ev="ev"
            :active="isWorkbench && ev.id === activeId"
            completed
            :menu-open="openTaskMenuId === ev.id"
            :show-move-to-folder="folderStore.foldersEnabled"
            @select="goEvent"
            @rename="onRenameFromMenu"
            @move-to-folder="onMoveToFolderFromMenu"
            @delete="onDeleteFromMenu"
            @menu-visible="setTaskMenuVisible"
          />
        </ul>
      </div>
    </section>

    <SidebarUserFooter />

    <SidebarMoveToFolderDialog v-model:visible="moveDialogVisible" :event="moveDialogEvent" />

    <el-drawer
      v-model="notifyDrawerVisible"
      title="通知中心"
      size="360px"
      direction="rtl"
    >
      <div class="notify-actions">
        <el-button text type="primary" @click="notificationStore.markAllRead">全部标记已读</el-button>
      </div>
      <ul class="notify-list">
        <li v-for="item in notificationStore.items" :key="item.id">
          <button
            type="button"
            class="notify-item"
            :class="{ unread: !item.read }"
            @click="onOpenNotification(item.eventId, item.id)"
          >
            <div class="notify-item-title">{{ item.title }}</div>
            <div class="notify-item-summary">{{ item.summary }}</div>
          </button>
        </li>
      </ul>
    </el-drawer>
  </aside>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 16px 12px;
  background: var(--color-bg-sidebar);
  border-right: 1px solid var(--color-border);
  overflow: hidden;
}

.brand {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.section-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  padding-left: 4px;
}

.notify-pill {
  min-width: 18px;
  height: 18px;
  border-radius: 9px;
  padding: 0 6px;
  font-size: 11px;
  line-height: 18px;
  text-align: center;
  color: #fff;
  background: var(--de-primary);
}

.notify-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-text-secondary);
  position: relative;
  cursor: pointer;

  &:hover {
    background: var(--color-bg-elevated);
  }

  .notify-pill {
    position: absolute;
    top: -4px;
    right: -6px;
  }
}

.section-title {
  @include text-label;
  text-transform: none;
  letter-spacing: 0.01em;
  font-size: var(--de-font-sm);
  color: var(--color-text-secondary);
}

.sidebar-primary-actions {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
  width: 100%;

  :deep(.el-button + .el-button) {
    margin-left: 0;
  }
}

.btn-new,
.btn-dashboard {
  width: 100%;
  height: 40px;
  margin: 0;
  font-weight: 600;
  border-radius: var(--de-radius-md);
  justify-content: center;
  gap: 6px;
  transition:
    background var(--de-transition-base),
    border-color var(--de-transition-base),
    color var(--de-transition-base),
    box-shadow var(--de-transition-base);
}

.btn-new {
  &--active {
    box-shadow: var(--de-focus-ring);
  }
}

.btn-dashboard {
  border: 1px solid var(--de-border);
  background: var(--de-surface-0);
  color: var(--de-text-secondary);

  &:hover {
    border-color: var(--de-primary-border);
    color: var(--de-primary);
    background: var(--de-primary-soft);
  }

  &--active {
    border-color: var(--de-primary-border);
    color: var(--de-primary);
    background: var(--de-primary-soft);
    box-shadow: var(--de-focus-ring);
  }
}

.section {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  @include scroll-panel;
}

.drop-group {
  border-radius: var(--radius-md);
  transition: background 0.12s ease;

  &--active {
    background: var(--color-primary-soft);
  }
}

.section--dragging-event .drop-group .conv-list .conv-row:not(.conv-row--dragging) {
  pointer-events: none;
}

.group-label {
  @include text-label;
  text-transform: none;
  letter-spacing: 0.02em;
  font-size: var(--de-font-xs);
  padding: var(--space-2) 4px 6px;

  &.completed {
    margin-top: 8px;
  }
}

.conv-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.notify-actions {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 8px;
}

.notify-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.notify-item {
  width: 100%;
  text-align: left;
  border: 1px solid var(--de-border);
  border-radius: var(--de-radius-md);
  padding: 10px;
  background: var(--de-bg-card);
  cursor: pointer;
}

.notify-item.unread {
  border-color: var(--de-primary);
}

.notify-item-title {
  font-size: 13px;
  font-weight: 600;
}

.notify-item-summary {
  margin-top: 4px;
  font-size: 12px;
  color: var(--de-text-secondary);
}
</style>

<style lang="scss">
.sidebar-task-menu-popper.el-popover.el-popper {
  min-width: 148px;
  padding: 4px;
  border: 1px solid var(--de-border);
  border-radius: var(--de-radius-lg);
  box-shadow: 0 4px 16px rgb(0 0 0 / 0.08);
}

.sidebar-task-menu-popper .task-menu {
  list-style: none;
  margin: 0;
  padding: 0;
}

.sidebar-task-menu-popper .task-menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 8px;
  border: none;
  border-radius: var(--de-radius-md);
  background: transparent;
  cursor: pointer;
  font-size: 13px;
  font-weight: 500;
  color: var(--de-text);
  text-align: left;
  white-space: nowrap;

  &:hover {
    background: var(--de-bg-page);
  }

  &--danger:hover {
    color: var(--de-danger);
    background: var(--de-danger-bg);
  }
}

.sidebar-task-menu-popper .menu-icon {
  font-size: 14px;
  color: var(--de-text-secondary);
}

.sidebar-task-menu-popper .task-menu-item--danger:hover .menu-icon {
  color: var(--de-danger);
}
</style>
