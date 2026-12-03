<script setup lang="ts">
import { computed, ref } from 'vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import {
  ArrowDown,
  ArrowRight,
  Delete as DeleteIcon,
  EditPen,
  MoreFilled,
  Plus
} from '@element-plus/icons-vue';
import SidebarConvRow from '@/components/layout/SidebarConvRow.vue';
import { useEventFolderStore } from '@/store/eventFolders';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import type { DeEventSummary } from '@/types/workbench';
import { isFolderCollapsed, writeFolderCollapsed } from '@/utils/sidebarFolderCollapse';
import {
  activeDropZoneId,
  clearDropHighlight,
  clearFolderReorderIndicator,
  computeFolderReorderIds,
  createDropZoneHandlers,
  createFolderReorderTargetHandlers,
  folderDropZoneId,
  folderReorderIndicator,
  isSessionDrag,
  readDraggedEventId,
  resetSidebarDragState,
  setSidebarDragPayload,
  sidebarDragPayload
} from '@/utils/sidebarDragDrop';

defineProps<{
  activeId: string;
  isWorkbench: boolean;
  openTaskMenuId: string;
}>();

const emit = defineEmits<{
  select: [id: string];
  rename: [ev: DeEventSummary];
  moveToFolder: [ev: DeEventSummary];
  delete: [ev: DeEventSummary];
  menuVisible: [id: string, visible: boolean];
}>();

const folderStore = useEventFolderStore();
const eventStore = useWorkbenchEventStore();

const openFolderMenuId = ref('');
const draggingFolderId = ref('');

const collapsedMap = ref<Record<string, boolean>>({});

function folderDropHandlers(folderId: string) {
  return createDropZoneHandlers(folderDropZoneId(folderId));
}

function folderReorderHandlers(folderId: string) {
  return createFolderReorderTargetHandlers(folderId);
}

const isDraggingEvent = computed(() => sidebarDragPayload.value?.kind === 'event');
const isDraggingFolderActive = computed(() => sidebarDragPayload.value?.kind === 'folder');

function isDraggingFolder(folderId: string): boolean {
  return sidebarDragPayload.value?.kind === 'folder' && sidebarDragPayload.value.id === folderId;
}

function isInsertBefore(folderId: string): boolean {
  const indicator = folderReorderIndicator.value;
  return indicator?.targetFolderId === folderId && indicator.position === 'before';
}

function isInsertAfter(folderId: string): boolean {
  const indicator = folderReorderIndicator.value;
  return indicator?.targetFolderId === folderId && indicator.position === 'after';
}

function isCollapsed(folderId: string): boolean {
  return collapsedMap.value[folderId] ?? isFolderCollapsed(folderId);
}

function toggleCollapsed(folderId: string) {
  const next = !isCollapsed(folderId);
  collapsedMap.value = { ...collapsedMap.value, [folderId]: next };
  writeFolderCollapsed(folderId, next);
}

function setFolderMenuVisible(id: string, visible: boolean) {
  openFolderMenuId.value = visible ? id : '';
}

async function onCreateFolder() {
  try {
    const { value } = await ElMessageBox.prompt('请输入文件夹名称', '新建文件夹', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：报关项目',
      inputValidator: (val: string) => {
        if (!val?.trim()) return '名称不能为空';
        if (val.trim().length > 80) return '名称不能超过 80 个字符';
        return true;
      }
    });
    if (!value?.trim()) return;
    await folderStore.createFolder(value.trim());
    ElMessage.success('文件夹已创建');
  } catch (error) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error('创建失败，请稍后重试');
  }
}

async function onRenameFolder(folderId: string, currentName: string) {
  openFolderMenuId.value = '';
  try {
    const { value } = await ElMessageBox.prompt('请输入新的文件夹名称', '重命名文件夹', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: currentName,
      inputValidator: (val: string) => {
        if (!val?.trim()) return '名称不能为空';
        if (val.trim().length > 80) return '名称不能超过 80 个字符';
        return true;
      }
    });
    if (!value?.trim()) return;
    await folderStore.renameFolder(folderId, value.trim());
    ElMessage.success('文件夹已重命名');
  } catch (error) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error('重命名失败，请稍后重试');
  }
}

async function onDeleteFolder(folderId: string, name: string, count: number) {
  openFolderMenuId.value = '';
  try {
    await ElMessageBox.confirm(
      count > 0
        ? `将删除文件夹「${name}」，其中 ${count} 个会话会移回列表。确定继续吗？`
        : `确定删除文件夹「${name}」吗？`,
      '删除文件夹',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger'
      }
    );
    await folderStore.deleteFolder(folderId);
    ElMessage.success('文件夹已删除');
  } catch (error) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error('删除失败，请稍后重试');
  }
}

async function onDropToFolder(event: DragEvent, folderId: string) {
  event.preventDefault();
  clearDropHighlight();
  const eventId = readDraggedEventId(event);
  if (!eventId) return;
  if (folderStore.eventIdToFolderId[eventId] === folderId) {
    resetSidebarDragState();
    return;
  }
  resetSidebarDragState();
  await folderStore.moveEventToFolder(eventId, folderId);
}

function onFolderDragStart(folderId: string) {
  draggingFolderId.value = folderId;
  setSidebarDragPayload({ kind: 'folder', id: folderId });
}

function onFolderDragEnd() {
  draggingFolderId.value = '';
  clearFolderReorderIndicator();
}

async function onFolderDrop(event: DragEvent, folderId: string) {
  event.preventDefault();

  if (isSessionDrag()) {
    await onDropToFolder(event, folderId);
    return;
  }

  event.stopPropagation();

  const draggedFolder = draggingFolderId.value || sidebarDragPayload.value?.id;
  const indicator = folderReorderIndicator.value;
  draggingFolderId.value = '';
  clearFolderReorderIndicator();

  if (!draggedFolder || !indicator) return;
  if (draggedFolder === indicator.targetFolderId) return;

  const next = computeFolderReorderIds(
    folderStore.folders.map((f) => f.id),
    draggedFolder,
    indicator.targetFolderId,
    indicator.position
  );

  try {
    await folderStore.reorderFolders(next);
  } catch {
    ElMessage.error('调整文件夹顺序失败');
  }
}

const folderRows = computed(() =>
  folderStore.folders.map((folder) => ({
    folder,
    events: eventStore.eventsInFolder(folder.id)
  }))
);
</script>

<template>
  <div
    v-if="folderStore.foldersEnabled"
    class="folder-section"
    :class="{
      'folder-section--dragging-event': isDraggingEvent,
      'folder-section--dragging-folder': isDraggingFolderActive
    }"
  >
    <div class="group-label folder-section-hd">
      <span>文件夹 ({{ folderStore.folders.length }})</span>
      <button type="button" class="folder-add-btn" aria-label="新建文件夹" @click="onCreateFolder">
        <el-icon><Plus /></el-icon>
      </button>
    </div>

    <div
      v-for="{ folder, events: folderEvents } in folderRows"
      :key="folder.id"
      class="folder-block"
      :class="{
        'folder-block--drop': activeDropZoneId === folderDropZoneId(folder.id),
        'folder-block--insert-before': isInsertBefore(folder.id),
        'folder-block--insert-after': isInsertAfter(folder.id)
      }"
      @dragover="folderDropHandlers(folder.id).onDragOver"
      @dragleave="folderDropHandlers(folder.id).onDragLeave"
      @drop="onDropToFolder($event, folder.id)"
    >
      <div
        class="folder-head"
        draggable="true"
        :class="{ 'folder-head--dragging': isDraggingFolder(folder.id) }"
        :aria-grabbed="isDraggingFolder(folder.id) ? 'true' : 'false'"
        @dragstart="onFolderDragStart(folder.id)"
        @dragend="onFolderDragEnd"
        @dragover="folderReorderHandlers(folder.id).onDragOver"
        @dragleave="folderReorderHandlers(folder.id).onDragLeave"
        @drop="onFolderDrop($event, folder.id)"
      >
        <button
          type="button"
          class="folder-collapse"
          draggable="false"
          :aria-expanded="!isCollapsed(folder.id)"
          @click="toggleCollapsed(folder.id)"
        >
          <el-icon>
            <ArrowDown v-if="!isCollapsed(folder.id)" />
            <ArrowRight v-else />
          </el-icon>
        </button>
        <span class="folder-name">{{ folder.name }}</span>
        <span class="folder-count">{{ folderEvents.length }}</span>
        <el-popover
          :visible="openFolderMenuId === folder.id"
          placement="right-start"
          :width="148"
          trigger="click"
          :show-arrow="false"
          :offset="6"
          popper-class="sidebar-task-menu-popper"
          @update:visible="(visible: boolean) => setFolderMenuVisible(folder.id, visible)"
        >
          <template #reference>
            <button
              type="button"
              class="folder-more"
              draggable="false"
              :class="{ 'folder-more--open': openFolderMenuId === folder.id }"
              :aria-label="`打开文件夹菜单：${folder.name}`"
              @click.stop
            >
              <el-icon><MoreFilled /></el-icon>
            </button>
          </template>
          <ul class="task-menu" role="menu">
            <li role="none">
              <button
                type="button"
                class="task-menu-item"
                role="menuitem"
                @click="onRenameFolder(folder.id, folder.name)"
              >
                <el-icon class="menu-icon"><EditPen /></el-icon>
                <span>重命名</span>
              </button>
            </li>
            <li role="none">
              <button
                type="button"
                class="task-menu-item task-menu-item--danger"
                role="menuitem"
                @click="onDeleteFolder(folder.id, folder.name, folderEvents.length)"
              >
                <el-icon class="menu-icon"><DeleteIcon /></el-icon>
                <span>删除</span>
              </button>
            </li>
          </ul>
        </el-popover>
      </div>

      <ul v-show="!isCollapsed(folder.id)" class="conv-list folder-conv-list">
        <SidebarConvRow
          v-for="ev in folderEvents"
          :key="ev.id"
          :ev="ev"
          :active="isWorkbench && ev.id === activeId"
          :completed="ev.status === 'completed'"
          :menu-open="openTaskMenuId === ev.id"
          :show-move-to-folder="folderStore.foldersEnabled"
          @select="emit('select', $event)"
          @rename="emit('rename', $event)"
          @move-to-folder="emit('moveToFolder', $event)"
          @delete="emit('delete', $event)"
          @menu-visible="(id, visible) => emit('menuVisible', id, visible)"
        />
      </ul>
    </div>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.folder-section {
  margin-bottom: 4px;

  &--dragging-event .folder-conv-list .conv-row:not(.conv-row--dragging) {
    pointer-events: none;
  }

  &--dragging-folder {
    cursor: grabbing;
  }
}

.folder-section-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.folder-add-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--color-text-secondary);
  cursor: pointer;

  &:hover {
    background: var(--color-bg-elevated);
    color: var(--de-primary);
  }
}

.folder-block {
  position: relative;
  margin-bottom: 4px;
  border-radius: var(--radius-md);
  transition: background 0.12s ease;

  &--drop {
    background: var(--color-primary-soft);
  }

  &--insert-before::before,
  &--insert-after::after {
    content: '';
    position: absolute;
    left: 8px;
    right: 8px;
    height: 2px;
    background: var(--de-primary);
    border-radius: 1px;
    pointer-events: none;
    z-index: 1;
    transition: opacity 0.16s ease;

    @media (prefers-reduced-motion: reduce) {
      transition: none;
    }
  }

  &--insert-before::before {
    top: -1px;
    box-shadow:
      -3px 0 0 0 var(--de-primary),
      3px 0 0 0 var(--de-primary);
  }

  &--insert-after::after {
    bottom: -1px;
    box-shadow:
      -3px 0 0 0 var(--de-primary),
      3px 0 0 0 var(--de-primary);
  }
}

.folder-head {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 6px 8px 6px 4px;
  border-radius: var(--radius-md);
  cursor: grab;
  transition: opacity 0.16s ease;

  @media (prefers-reduced-motion: reduce) {
    transition: none;
  }

  :deep(.el-popover__reference) {
    display: inline-flex;
    flex-shrink: 0;
    line-height: 0;
    border: none;
    background: transparent;
    box-shadow: none;
  }

  &:hover,
  &:focus-within {
    background: var(--color-bg-elevated);

    .folder-more {
      opacity: 1;
    }
  }

  &--dragging {
    opacity: 0.45;
    cursor: grabbing;
  }
}

.folder-collapse {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border: none;
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  flex-shrink: 0;
}

.folder-name {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.folder-count {
  font-size: 11px;
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.folder-more {
  width: 24px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin: 0;
  padding: 0;
  border: none;
  outline: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  opacity: 0;
  box-shadow: none;
  appearance: none;
  transition:
    opacity 0.16s ease,
    background 0.16s ease,
    color 0.16s ease;

  &:focus {
    outline: none;
    box-shadow: none;
  }

  &:focus-visible,
  &:hover,
  &--open {
    opacity: 1;
    background: var(--color-bg-elevated);
    color: var(--color-text-secondary);
    border: none;
    box-shadow: none;
  }
}

.folder-conv-list {
  padding-left: 8px;
}

.group-label {
  @include text-label;
  text-transform: none;
  letter-spacing: 0.02em;
  font-size: var(--de-font-xs);
  padding: var(--space-2) 4px 6px;
}

.conv-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
</style>
