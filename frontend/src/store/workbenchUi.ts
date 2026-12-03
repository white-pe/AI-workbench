import { defineStore } from 'pinia';
import { ref } from 'vue';
import type { DeWorkflowStep } from '@/types/workbench';
import type { SessionRightSectionsState } from '@/utils/sessionRightPanelLayout';

export const SIDEBAR_MIN_WIDTH = 212;
export const SIDEBAR_MAX_WIDTH = 320;
export const SIDEBAR_DEFAULT_WIDTH = 272;

export const RIGHT_PANEL_MIN_WIDTH = 280;
export const RIGHT_PANEL_MAX_WIDTH = 680;
export const RIGHT_PANEL_DEFAULT_WIDTH = 520;

function clampSidebarWidth(width: number) {
  return Math.min(SIDEBAR_MAX_WIDTH, Math.max(SIDEBAR_MIN_WIDTH, Math.round(width)));
}

function clampRightPanelWidth(width: number) {
  return Math.min(RIGHT_PANEL_MAX_WIDTH, Math.max(RIGHT_PANEL_MIN_WIDTH, Math.round(width)));
}

export type { SessionRightSectionsState } from '@/utils/sessionRightPanelLayout';

export interface SessionRightSectionSizes {
  workflow: number;
  files: number;
  members: number;
}

export {
  SESSION_SECTION_HEADER_HEIGHT,
  SESSION_SECTION_MIN_BODY,
  SESSION_SECTION_DEFAULT_RATIOS
} from '@/utils/sessionRightPanelLayout';

function defaultSessionRightSections(): SessionRightSectionsState {
  return { workflow: false, files: false, members: false };
}

export const useWorkbenchUiStore = defineStore('workbenchUi', () => {
  const sidebarCollapsed = ref(false);
  const sidebarWidth = ref(SIDEBAR_DEFAULT_WIDTH);
  const rightPanelCollapsed = ref(false);
  const rightPanelWidth = ref(RIGHT_PANEL_DEFAULT_WIDTH);
  const workflowDialogVisible = ref(false);
  const workflowDialogStep = ref<DeWorkflowStep | null>(null);
  const workbenchMode = ref<'dialog' | 'space'>('dialog');

  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value;
  }

  function toggleRightPanel() {
    rightPanelCollapsed.value = !rightPanelCollapsed.value;
  }

  function setSidebarWidth(width: number) {
    sidebarWidth.value = clampSidebarWidth(width);
  }

  function setRightPanelWidth(width: number) {
    rightPanelWidth.value = clampRightPanelWidth(width);
  }

  function openWorkflowStepDetail(step: DeWorkflowStep) {
    workflowDialogStep.value = step;
    workflowDialogVisible.value = true;
  }

  function closeWorkflowDialog() {
    workflowDialogVisible.value = false;
  }

  function setWorkbenchMode(mode: 'dialog' | 'space') {
    workbenchMode.value = mode;
  }

  /** Default expanded session right panel (e.g. on event switch or entering workbench). */
  const sessionRightPanelEpoch = ref(0);
  /** Per-section collapse in session right panel; true = collapsed. */
  const sessionRightSections = ref<SessionRightSectionsState>(defaultSessionRightSections());
  /** Expanded section pixel heights; null = use default ratios on next layout. */
  const sessionRightSectionSizes = ref<SessionRightSectionSizes | null>(null);
  /** Heights saved before collapsing a section. */
  const sessionRightSectionSavedSizes = ref<Partial<SessionRightSectionSizes>>({});

  function resetSessionRightPanel() {
    rightPanelCollapsed.value = false;
    rightPanelWidth.value = RIGHT_PANEL_DEFAULT_WIDTH;
    sessionRightSections.value = defaultSessionRightSections();
    sessionRightSectionSizes.value = null;
    sessionRightSectionSavedSizes.value = {};
    sessionRightPanelEpoch.value += 1;
  }

  return {
    sidebarCollapsed,
    sidebarWidth,
    rightPanelCollapsed,
    rightPanelWidth,
    workflowDialogVisible,
    workflowDialogStep,
    workbenchMode,
    sessionRightPanelEpoch,
    sessionRightSections,
    sessionRightSectionSizes,
    sessionRightSectionSavedSizes,
    toggleSidebar,
    toggleRightPanel,
    setSidebarWidth,
    setRightPanelWidth,
    setWorkbenchMode,
    resetSessionRightPanel,
    openWorkflowStepDetail,
    closeWorkflowDialog
  };
});
