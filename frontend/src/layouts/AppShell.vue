<script setup lang="ts">
import { ElNotification } from 'element-plus';
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import { connectUserNotificationStream } from '@/api/sse';
import LeftSidebar from '@/components/layout/LeftSidebar.vue';
import { useAuthStore } from '@/store/auth';
import { hydrateUserScopedStores } from '@/store/userScopedStores';
import { useNotificationStore } from '@/store/notification';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { useWorkbenchUiStore } from '@/store/workbenchUi';

const route = useRoute();
const authStore = useAuthStore();
const ui = useWorkbenchUiStore();
const eventStore = useWorkbenchEventStore();
const notificationStore = useNotificationStore();
const shellRef = ref<HTMLElement | null>(null);
const isResizingSidebar = ref(false);
let userStreamAbort: AbortController | null = null;

const isWorkbench = computed(() => route.name === 'Workbench');

const gridStyle = computed(() => {
  const columns = ui.sidebarCollapsed
    ? 'minmax(0, 1fr)'
    : `${ui.sidebarWidth}px minmax(0, 1fr)`;
  return {
    '--sidebar-width': `${ui.sidebarWidth}px`,
    display: 'grid',
    gridTemplateColumns: columns,
    gridTemplateRows: 'minmax(0, 1fr)',
    width: '100%',
    height: '100vh',
    minHeight: '480px',
    minWidth: '960px',
    boxSizing: 'border-box' as const,
    overflow: 'hidden'
  };
});

function onSidebarResizeMove(e: PointerEvent) {
  if (!isResizingSidebar.value || !shellRef.value) return;
  const rect = shellRef.value.getBoundingClientRect();
  ui.setSidebarWidth(e.clientX - rect.left);
}

function onSidebarResizeEnd() {
  if (!isResizingSidebar.value) return;
  isResizingSidebar.value = false;
  window.removeEventListener('pointermove', onSidebarResizeMove);
  window.removeEventListener('pointerup', onSidebarResizeEnd);
  document.body.style.cursor = '';
  document.body.style.userSelect = '';
}

function onSidebarResizeStart(e: PointerEvent) {
  e.preventDefault();
  isResizingSidebar.value = true;
  document.body.style.cursor = 'col-resize';
  document.body.style.userSelect = 'none';
  window.addEventListener('pointermove', onSidebarResizeMove);
  window.addEventListener('pointerup', onSidebarResizeEnd);
}

onUnmounted(onSidebarResizeEnd);

onMounted(async () => {
  if (!authStore.isAuthenticated) return;
  try {
    await hydrateUserScopedStores();
  } catch {
    /* ignore user-scoped store init errors */
  }
  userStreamAbort = new AbortController();
  void connectUserNotificationStream(
    {
      onNotification: (item) => {
        notificationStore.prependFromWs(item);
        if (eventStore.currentEventId && item.eventId === eventStore.currentEventId) return;
        ElNotification({
          title: item.title,
          message: item.summary,
          type: item.kind === 'event_invited' ? 'success' : 'info',
          duration: 4000
        });
      }
    },
    { signal: userStreamAbort.signal }
  );
});

onUnmounted(() => {
  userStreamAbort?.abort();
  userStreamAbort = null;
});
</script>

<template>
  <div
    ref="shellRef"
    class="de-workbench"
    :class="{
      'sidebar-hidden': ui.sidebarCollapsed,
      'is-workbench': isWorkbench,
      'is-resizing-sidebar': isResizingSidebar
    }"
    :style="gridStyle"
  >
    <LeftSidebar v-if="!ui.sidebarCollapsed" class="de-col-left" />
    <button
      v-if="!ui.sidebarCollapsed"
      type="button"
      class="sidebar-resizer"
      aria-label="调整左侧栏宽度"
      @pointerdown="onSidebarResizeStart"
    />
    <RouterView v-slot="{ Component }">
      <component :is="Component" />
    </RouterView>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;
@use '@/styles/workbench-tokens' as tokens;

.de-workbench {
  @include tokens.workbench-local-tokens;

  background: var(--de-bg-page);
  transition: grid-template-columns 0.2s ease;
  position: relative;
}

.is-resizing-sidebar {
  transition: none;
}

.de-col-left {
  grid-column: 1;
  min-width: 0;
  min-height: 0;
}

.sidebar-resizer {
  position: absolute;
  z-index: 20;
  top: 0;
  bottom: 0;
  left: calc(var(--sidebar-width) - 3px);
  width: 6px;
  border: 0;
  padding: 0;
  background: transparent;
  cursor: col-resize;

  &::after {
    content: '';
    position: absolute;
    top: 0;
    bottom: 0;
    left: 2px;
    width: 2px;
    background: transparent;
  }

  &:hover::after,
  &:focus-visible::after,
  .is-resizing-sidebar &::after {
    background: var(--de-primary);
    box-shadow: var(--de-focus-ring);
  }

  &:focus-visible {
    @include focus-ring;
  }
}

:deep(.de-col-full) {
  grid-column: 2;
  min-width: 0;
  min-height: 0;
  background-color: var(--de-bg-page);
  background-image: var(--de-bg-page-pattern);
  background-size: var(--de-bg-page-size);
}

.sidebar-hidden {
  :deep(.de-col-full) {
    grid-column: 1;
  }
}
</style>
