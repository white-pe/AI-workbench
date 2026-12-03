<script setup lang="ts">
import { computed } from 'vue';
import WorkflowStepDetailPanel from '@/components/shared/WorkflowStepDetailPanel.vue';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { useWorkbenchUiStore } from '@/store/workbenchUi';

const eventStore = useWorkbenchEventStore();
const ui = useWorkbenchUiStore();

const selectedStep = computed(() => ui.workflowDialogStep);

function ensureDialogMode() {
  if (ui.workbenchMode === 'space') {
    ui.setWorkbenchMode('dialog');
  }
}

function onViewArtifacts() {
  ensureDialogMode();
  if (ui.rightPanelCollapsed) {
    ui.toggleRightPanel();
  }
  ui.sessionRightSections.files = false;
  ui.closeWorkflowDialog();
}

function onScrollToMessage(messageId: string) {
  ensureDialogMode();
  eventStore.requestScrollToMessage(messageId);
  ui.closeWorkflowDialog();
}
</script>

<template>
  <el-dialog
    v-model="ui.workflowDialogVisible"
    :title="selectedStep?.title || '执行详情'"
    width="480px"
    append-to-body
    @close="ui.closeWorkflowDialog"
  >
    <WorkflowStepDetailPanel
      v-if="selectedStep"
      :step="selectedStep"
      :messages="eventStore.currentMessages"
      :files="eventStore.currentDetail.files"
      @view-artifacts="onViewArtifacts"
      @scroll-to-message="onScrollToMessage"
    />
    <template #footer>
      <el-button type="primary" @click="ui.closeWorkflowDialog">知道了</el-button>
    </template>
  </el-dialog>
</template>
