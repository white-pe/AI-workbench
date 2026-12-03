<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import { ArrowLeft } from '@element-plus/icons-vue';
import CenterPanel from '@/components/layout/CenterPanel.vue';
import RightPanel from '@/components/layout/RightPanel.vue';
import WorkbenchHeader from '@/components/workbench/WorkbenchHeader.vue';
import WorkbenchWorkflowStepDialog from '@/components/workbench/WorkbenchWorkflowStepDialog.vue';
import SpaceDashboard from '@/components/workbench/SpaceDashboard.vue';
import {
  RIGHT_PANEL_MAX_WIDTH,
  RIGHT_PANEL_MIN_WIDTH,
  useWorkbenchUiStore
} from '@/store/workbenchUi';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';

const ui = useWorkbenchUiStore();
const eventStore = useWorkbenchEventStore();

const isSpaceMode = computed(() => ui.workbenchMode === 'space');

const splitterKey = ref(0);
const rightPanelSize = ref(ui.rightPanelCollapsed ? 0 : ui.rightPanelWidth);

/** Collapsed width is 0; fixed min=280 would clamp 0 back to 280 and require a second collapse click. */
const rightPanelMin = computed(() =>
  rightPanelSize.value <= 0 ? 0 : RIGHT_PANEL_MIN_WIDTH
);

function applyRightPanelSizeFromStore() {
  rightPanelSize.value = ui.rightPanelCollapsed ? 0 : ui.rightPanelWidth;
}

watch(
  () => ui.rightPanelCollapsed,
  (collapsed, wasCollapsed) => {
    applyRightPanelSizeFromStore();
    // Fresh splitter has no collapse cache after route leave; remount on expand to fix layout.
    if (wasCollapsed && !collapsed) {
      splitterKey.value += 1;
    }
  }
);

watch(
  () => ui.sessionRightPanelEpoch,
  () => {
    applyRightPanelSizeFromStore();
    splitterKey.value += 1;
  }
);

function syncRightPanelFromSizes(sizes: number[]) {
  const rightSize = sizes[1] ?? 0;
  if (rightSize <= 0) {
    ui.rightPanelCollapsed = true;
    rightPanelSize.value = 0;
    return;
  }
  ui.rightPanelCollapsed = false;
  ui.setRightPanelWidth(rightSize);
  rightPanelSize.value = ui.rightPanelWidth;
}

function onRightResizeEnd(_index: number, sizes: number[]) {
  syncRightPanelFromSizes(sizes);
}

function onSplitterCollapse(_index: number, _type: string, sizes: number[]) {
  syncRightPanelFromSizes(sizes);
}

function expandRightPanel() {
  if (!ui.rightPanelCollapsed) return;
  ui.rightPanelCollapsed = false;
}

watch(
  () => eventStore.currentEventId,
  () => {
    ui.setWorkbenchMode('dialog');
  }
);

onMounted(() => {
  void nextTick(() => {
    applyRightPanelSizeFromStore();
  });
});
</script>

<template>
  <div class="workbench-shell">
    <WorkbenchHeader />
    <WorkbenchWorkflowStepDialog />
    <div v-if="isSpaceMode" class="workbench-body workbench-body--space de-enter">
      <SpaceDashboard />
    </div>
    <div v-else class="workbench-body workbench-body--session de-enter">
      <button
        v-if="ui.rightPanelCollapsed"
        type="button"
        class="right-panel-expand-tab"
        aria-label="展开右侧栏"
        title="展开右侧栏"
        @click="expandRightPanel"
      >
        <el-icon><ArrowLeft /></el-icon>
      </button>
      <el-splitter
        :key="splitterKey"
        class="session-splitter"
        :class="{ 'is-right-collapsed': ui.rightPanelCollapsed }"
        @resize-end="onRightResizeEnd"
        @collapse="onSplitterCollapse"
      >
        <el-splitter-panel :min="0">
          <CenterPanel class="workbench-center" />
        </el-splitter-panel>
        <el-splitter-panel
          v-model:size="rightPanelSize"
          :min="rightPanelMin"
          :max="RIGHT_PANEL_MAX_WIDTH"
          :collapsible="!ui.rightPanelCollapsed"
        >
          <RightPanel class="workbench-right" />
        </el-splitter-panel>
      </el-splitter>
    </div>
  </div>
</template>

<style scoped lang="scss">
.workbench-shell {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  height: 100%;
  min-width: 0;
  min-height: 0;
  background: transparent;
  box-shadow: var(--shadow-sm);
}

.workbench-body {
  min-height: 0;
  min-width: 0;
  overflow: hidden;
}

.workbench-body--session {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.workbench-body--space {
  display: flex;
  flex-direction: column;
}

.right-panel-expand-tab {
  position: absolute;
  z-index: 24;
  top: 50%;
  right: 0;
  transform: translateY(-50%);
  display: grid;
  place-items: center;
  width: 32px;
  height: 48px;
  padding: 0;
  border: 1px solid var(--color-border);
  border-right: 0;
  border-radius: 10px 0 0 10px;
  background: var(--color-bg-elevated);
  color: var(--color-text-secondary);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  transition:
    background 0.15s ease,
    color 0.15s ease,
    border-color 0.15s ease;

  &:hover {
    background: var(--color-primary-soft);
    color: var(--color-primary);
    border-color: var(--color-primary-border);
  }

  :deep(.el-icon) {
    font-size: 18px;
  }
}

.session-splitter {
  flex: 1;
  height: 100%;
  min-height: 0;
  min-width: 0;

  :deep(.el-splitter-panel) {
    min-width: 0;
    overflow: hidden;
  }

  :deep(.el-splitter-bar__dragger-horizontal) {
    &::before,
    &::after {
      transition: background-color 0.15s ease;
    }

    &:hover:not(.is-disabled)::before {
      background-color: var(--color-primary);
    }
  }

  :deep(.el-splitter-bar__horizontal-collapse-icon-end) {
    width: 28px;
    height: 44px;
    border-radius: 8px;
    border: 1px solid var(--color-border);
    background: var(--color-bg-elevated);
    box-shadow: var(--shadow-sm);
    color: var(--color-text-secondary);

    &:hover {
      color: var(--color-primary);
      background: var(--color-primary-soft);
      border-color: var(--color-primary-border);
    }

    .el-icon {
      font-size: 16px;
    }
  }

  /* Collapsed: only right-panel-expand-tab; bar still renders a start collapse affordance otherwise. */
  &.is-right-collapsed {
    :deep(.el-splitter-bar) {
      visibility: hidden;
      pointer-events: none;
    }
  }
}

.workbench-center {
  min-width: 0;
  min-height: 0;
  height: 100%;
}

.workbench-right {
  min-width: 0;
  min-height: 0;
  height: 100%;
}
</style>
