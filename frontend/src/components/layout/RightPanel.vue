<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { useWorkbenchUiStore } from '@/store/workbenchUi';
import MemberList from '@/components/shared/MemberList.vue';
import WorkflowTimeline from '@/components/shared/WorkflowTimeline.vue';
import * as filesApi from '@/api/files';
import FileList from '@/components/shared/FileList.vue';
import RightPanelSection from '@/components/layout/RightPanelSection.vue';
import BrowserExecutionScreenshots from '@/components/messages/BrowserExecutionScreenshots.vue';
import { buildBrowserExecutionScreenshotsFromMessages } from '@/utils/browserScreenshots';
import {
  clampSessionSectionSizes,
  defaultSectionSizes,
  minSectionHeight,
  scaleSectionSizes,
  SESSION_SECTION_KEYS,
  type SessionSectionKey,
  type SessionRightSectionSizes
} from '@/utils/sessionRightPanelLayout';

const eventStore = useWorkbenchEventStore();
const ui = useWorkbenchUiStore();
const fullChainDrawerVisible = ref(false);
const allFilesDrawerVisible = ref(false);

const panelStackRef = ref<HTMLElement | null>(null);
const splitterKey = ref(0);
const workflowSize = ref(200);
const filesSize = ref(140);
const membersSize = ref(100);
const lastContainerHeight = ref(0);
const isApplyingLayout = ref(false);

let resizeObserver: ResizeObserver | null = null;

const memberCount = computed(() => eventStore.currentDetail.members.length);
const browserScreenshots = computed(() =>
  buildBrowserExecutionScreenshotsFromMessages(eventStore.currentMessages)
);

function minSizeFor(key: SessionSectionKey) {
  return minSectionHeight(key, ui.sessionRightSections);
}

function readCurrentSizes(): SessionRightSectionSizes {
  return {
    workflow: workflowSize.value,
    files: filesSize.value,
    members: membersSize.value
  };
}

function applySizes(sizes: SessionRightSectionSizes) {
  isApplyingLayout.value = true;
  workflowSize.value = sizes.workflow;
  filesSize.value = sizes.files;
  membersSize.value = sizes.members;
  void nextTick(() => {
    isApplyingLayout.value = false;
  });
}

function resolveSizes(containerHeight: number): SessionRightSectionSizes {
  const collapsed = ui.sessionRightSections;
  if (containerHeight <= 0) {
    return defaultSectionSizes(400, collapsed);
  }

  if (ui.sessionRightSectionSizes) {
    return clampSessionSectionSizes(ui.sessionRightSectionSizes, containerHeight, collapsed);
  }

  return defaultSectionSizes(containerHeight, collapsed);
}

function syncPanelSizesFromStore() {
  const el = panelStackRef.value;
  if (!el) return;

  const containerHeight = el.clientHeight;
  if (containerHeight <= 0) return;

  const previousHeight = lastContainerHeight.value;
  let sizes: SessionRightSectionSizes;

  if (ui.sessionRightSectionSizes && previousHeight > 0 && previousHeight !== containerHeight) {
    sizes = scaleSectionSizes(
      ui.sessionRightSectionSizes,
      previousHeight,
      containerHeight,
      ui.sessionRightSections
    );
    ui.sessionRightSectionSizes = { ...sizes };
  } else {
    sizes = resolveSizes(containerHeight);
  }

  lastContainerHeight.value = containerHeight;
  applySizes(sizes);
}

function persistExpandedSizes(sizes: SessionRightSectionSizes) {
  const collapsed = ui.sessionRightSections;
  ui.sessionRightSectionSizes = {
    workflow: collapsed.workflow ? ui.sessionRightSectionSizes?.workflow ?? sizes.workflow : sizes.workflow,
    files: collapsed.files ? ui.sessionRightSectionSizes?.files ?? sizes.files : sizes.files,
    members: collapsed.members ? ui.sessionRightSectionSizes?.members ?? sizes.members : sizes.members
  };
}

function onSectionResizeEnd(_index: number, sizes: number[]) {
  if (isApplyingLayout.value || sizes.length < 3) return;

  const el = panelStackRef.value;
  if (!el) return;

  const containerHeight = el.clientHeight;
  const next = clampSessionSectionSizes(
    {
      workflow: sizes[0] ?? workflowSize.value,
      files: sizes[1] ?? filesSize.value,
      members: sizes[2] ?? membersSize.value
    },
    containerHeight,
    ui.sessionRightSections
  );

  lastContainerHeight.value = containerHeight;
  persistExpandedSizes(next);
  applySizes(next);
}

function handleSectionCollapseChange(key: SessionSectionKey, isCollapsed: boolean) {
  const current = readCurrentSizes();

  if (isCollapsed) {
    ui.sessionRightSectionSavedSizes = {
      ...ui.sessionRightSectionSavedSizes,
      [key]: current[key]
    };
  } else {
    const saved = ui.sessionRightSectionSavedSizes[key];
    if (saved != null) {
      const next = { ...current, [key]: saved };
      const el = panelStackRef.value;
      const containerHeight = el?.clientHeight ?? lastContainerHeight.value;
      const clamped = clampSessionSectionSizes(next, containerHeight, ui.sessionRightSections);
      persistExpandedSizes(clamped);
      applySizes(clamped);
      const { [key]: _removed, ...rest } = ui.sessionRightSectionSavedSizes;
      ui.sessionRightSectionSavedSizes = rest;
      return;
    }
  }

  syncPanelSizesFromStore();
}

function openFullChain() {
  fullChainDrawerVisible.value = true;
}

function openAllFiles() {
  allFilesDrawerVisible.value = true;
}

function setupResizeObserver() {
  resizeObserver?.disconnect();
  const el = panelStackRef.value;
  if (!el) return;

  resizeObserver = new ResizeObserver(() => {
    if (isApplyingLayout.value) return;
    syncPanelSizesFromStore();
  });
  resizeObserver.observe(el);
}

onMounted(() => {
  void nextTick(() => {
    syncPanelSizesFromStore();
    setupResizeObserver();
  });
});

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  resizeObserver = null;
});

watch(
  () => ui.sessionRightPanelEpoch,
  () => {
    lastContainerHeight.value = 0;
    splitterKey.value += 1;
    void nextTick(() => {
      syncPanelSizesFromStore();
      setupResizeObserver();
    });
  }
);

watch(
  () => ({ ...ui.sessionRightSections }),
  (next, prev) => {
    if (!prev || isApplyingLayout.value) return;
    for (const key of SESSION_SECTION_KEYS) {
      if (next[key] !== prev[key]) {
        handleSectionCollapseChange(key, next[key]);
      }
    }
  }
);

watch(
  () => ui.rightPanelCollapsed,
  (collapsed, wasCollapsed) => {
    if (wasCollapsed && !collapsed) {
      void nextTick(() => syncPanelSizesFromStore());
    }
  }
);
</script>

<template>
  <aside class="right">
    <div ref="panelStackRef" class="panel-stack-host">
      <el-splitter
        :key="splitterKey"
        layout="vertical"
        class="panel-stack"
        @resize-end="onSectionResizeEnd"
      >
      <el-splitter-panel v-model:size="workflowSize" :min="minSizeFor('workflow')">
        <RightPanelSection v-model:collapsed="ui.sessionRightSections.workflow" title="意图推理链">
          <BrowserExecutionScreenshots
            :event-id="eventStore.currentEventId"
            :screenshots="browserScreenshots"
            :screenshot-access-by-path="eventStore.screenshotAccessByPath"
          />
          <WorkflowTimeline :steps="eventStore.currentDetail.workflow" clickable />
          <template #footer>
            <button type="button" class="section-footer-link" @click="openFullChain">
              查看完整推理链路 →
            </button>
          </template>
        </RightPanelSection>
      </el-splitter-panel>

      <el-splitter-panel v-model:size="filesSize" :min="minSizeFor('files')">
        <RightPanelSection
          v-model:collapsed="ui.sessionRightSections.files"
          title="文件列表"
          tone="alt"
        >
          <FileList
            layout="table"
            :event-id="eventStore.currentEventId"
            :files="filesApi.filterHumanVisibleFiles(eventStore.currentDetail.files)"
          />
          <template #footer>
            <button type="button" class="section-footer-link" @click="openAllFiles">
              查看全部文件 →
            </button>
          </template>
        </RightPanelSection>
      </el-splitter-panel>

      <el-splitter-panel v-model:size="membersSize" :min="minSizeFor('members')">
        <RightPanelSection
          v-model:collapsed="ui.sessionRightSections.members"
          :title="`成员 (${memberCount})`"
        >
          <MemberList layout="grid" :members="eventStore.currentDetail.members" />
        </RightPanelSection>
      </el-splitter-panel>

      <el-splitter-panel class="panel-stack-filler-panel" :min="0" :resizable="false">
        <div class="panel-stack-filler" aria-hidden="true" />
      </el-splitter-panel>
      </el-splitter>
    </div>

    <el-drawer
      v-model="fullChainDrawerVisible"
      class="de-session-drawer"
      title="完整推理链路"
      direction="rtl"
      size="420px"
      append-to-body
      destroy-on-close
    >
      <div class="chain-drawer">
        <p class="chain-note">
          这里展示当前事件绑定的完整意图链投影，节点状态会随后端执行和 SSE 推送更新。
        </p>
        <WorkflowTimeline :steps="eventStore.currentDetail.workflow" clickable />
      </div>
    </el-drawer>

    <el-drawer
      v-model="allFilesDrawerVisible"
      class="de-session-drawer"
      title="全部文件"
      direction="rtl"
      size="420px"
      append-to-body
      destroy-on-close
    >
      <FileList
        layout="table"
        :event-id="eventStore.currentEventId"
        :files="filesApi.filterHumanVisibleFiles(eventStore.currentDetail.files)"
      />
    </el-drawer>
  </aside>
</template>

<style scoped lang="scss">
.right {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
  border-left: 1px solid var(--color-border);
  background: color-mix(in srgb, var(--color-bg-elevated) 92%, transparent);
  backdrop-filter: blur(var(--backdrop-blur));
}

.panel-stack-host {
  flex: 1;
  min-height: 0;
  height: 100%;
  overflow: hidden;
}

.panel-stack {
  height: 100%;

  :deep(.el-splitter-panel) {
    min-height: 0;
    overflow: hidden;
  }

  :deep(.el-splitter-bar__dragger-vertical) {
    &::before,
    &::after {
      transition: background-color 0.15s ease;
    }

    &:hover:not(.is-disabled)::before {
      background-color: var(--color-primary);
    }
  }

  :deep(.panel-stack-filler-panel) {
    pointer-events: none;
    background: transparent;
  }

  :deep(.panel-stack-filler-panel + .el-splitter-bar) {
    display: none;
  }

  :deep(.el-splitter-bar:has(+ .panel-stack-filler-panel)) {
    display: none;
  }
}

.panel-stack-filler {
  height: 100%;
  min-height: 0;
}

.section-footer-link {
  border: none;
  background: none;
  padding: 4px 0 0;
  font-size: 12px;
  color: var(--color-primary);
  cursor: pointer;

  &:hover {
    text-decoration: underline;
  }
}

.chain-drawer {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.chain-note {
  margin: 0;
  padding: var(--space-3);
  border: 1px solid var(--color-primary-border);
  border-radius: var(--radius-md);
  background: var(--color-primary-soft);
  font-size: var(--de-font-sm);
  color: var(--color-text-secondary);
  line-height: var(--de-leading-relaxed);
}
</style>
