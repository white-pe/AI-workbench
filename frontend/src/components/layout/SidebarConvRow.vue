<script setup lang="ts">
import { computed } from 'vue';
import { Delete as DeleteIcon, EditPen, Folder, MoreFilled } from '@element-plus/icons-vue';
import type { DeEventSummary } from '@/types/workbench';
import { resetSidebarDragState, setSidebarDragPayload, sidebarDragPayload } from '@/utils/sidebarDragDrop';

const props = defineProps<{
  ev: DeEventSummary;
  active: boolean;
  completed?: boolean;
  menuOpen: boolean;
  showMoveToFolder?: boolean;
}>();

const isDraggingSelf = computed(
  () =>
    sidebarDragPayload.value?.kind === 'event' && sidebarDragPayload.value.id === props.ev.id
);

const emit = defineEmits<{
  select: [id: string];
  rename: [ev: DeEventSummary];
  moveToFolder: [ev: DeEventSummary];
  delete: [ev: DeEventSummary];
  menuVisible: [id: string, visible: boolean];
}>();

function onDragStart(event: DragEvent, eventId: string) {
  if (!event.dataTransfer) return;
  event.dataTransfer.setData('text/plain', eventId);
  event.dataTransfer.effectAllowed = 'move';
  setSidebarDragPayload({ kind: 'event', id: eventId });
}

function onDragEnd() {
  resetSidebarDragState();
}
</script>

<template>
  <li
    class="conv-row"
    :class="{ active, completed, 'conv-row--dragging': isDraggingSelf }"
    draggable="true"
    @dragstart="onDragStart($event, ev.id)"
    @dragend="onDragEnd"
  >
    <button type="button" class="conv-main" draggable="false" :class="{ completed }" @click="emit('select', ev.id)">
      <span class="conv-title">{{ ev.title }}</span>
      <span v-if="ev.hasPendingHumanAction" class="pending-dot" />
    </button>
    <el-popover
      :visible="menuOpen"
      placement="right-start"
      :width="148"
      trigger="click"
      :show-arrow="false"
      :offset="6"
      popper-class="sidebar-task-menu-popper"
      @update:visible="(visible: boolean) => emit('menuVisible', ev.id, visible)"
    >
      <template #reference>
        <button
          type="button"
          class="conv-more"
          draggable="false"
          :class="{ 'conv-more--open': menuOpen }"
          :aria-label="`打开任务菜单：${ev.title}`"
          @click.stop
        >
          <el-icon><MoreFilled /></el-icon>
        </button>
      </template>

      <ul class="task-menu" role="menu">
        <li role="none">
          <button type="button" class="task-menu-item" role="menuitem" @click="emit('rename', ev)">
            <el-icon class="menu-icon"><EditPen /></el-icon>
            <span>重命名</span>
          </button>
        </li>
        <li v-if="showMoveToFolder" role="none">
          <button
            type="button"
            class="task-menu-item"
            role="menuitem"
            @click="emit('moveToFolder', ev)"
          >
            <el-icon class="menu-icon"><Folder /></el-icon>
            <span>移动到文件夹</span>
          </button>
        </li>
        <li role="none">
          <button
            type="button"
            class="task-menu-item task-menu-item--danger"
            role="menuitem"
            @click="emit('delete', ev)"
          >
            <el-icon class="menu-icon"><DeleteIcon /></el-icon>
            <span>删除</span>
          </button>
        </li>
      </ul>
    </el-popover>
  </li>
</template>

<style scoped lang="scss">
.conv-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 8px 10px 12px;
  border-radius: var(--radius-md);
  color: inherit;
  position: relative;
  cursor: grab;

  &::before {
    content: '';
    position: absolute;
    left: 0;
    top: 8px;
    bottom: 8px;
    width: 3px;
    border-radius: 2px;
    background: transparent;
  }

  transition: background var(--de-transition-base);

  &:hover {
    background: var(--color-bg-elevated);
  }

  &.active {
    background: var(--color-primary-soft);
    box-shadow: var(--shadow-sm);

    &::before {
      background: var(--color-primary);
    }
  }

  &.completed .conv-title {
    color: var(--color-text-muted);
  }

  &.completed.active .conv-title {
    color: var(--color-text);
  }

  &:hover .conv-more {
    opacity: 1;
  }
}

.conv-main {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  padding: 0;
  border: none;
  background: transparent;
  cursor: pointer;
  text-align: left;
  color: inherit;
}

.pending-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--de-danger);
  margin-left: 8px;
  flex-shrink: 0;
}

.conv-more {
  width: 24px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  opacity: 0;
  transition:
    opacity 0.16s ease,
    background 0.16s ease,
    color 0.16s ease;

  &:focus-visible,
  &:hover,
  &--open {
    opacity: 1;
    background: var(--color-bg-elevated);
    color: var(--color-text-secondary);
  }
}

.conv-title {
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
  min-width: 0;
}
</style>
