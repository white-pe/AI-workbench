<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { ApiError } from '@/api/client';
import * as agentsApi from '@/api/agents';
import * as managersApi from '@/api/managers';
import AgentSelectGrid from './AgentSelectGrid.vue';
import ManagerSelectGrid from './ManagerSelectGrid.vue';
import TaskGuideComposer from './TaskGuideComposer.vue';
import TaskGuideMemberDialog from './TaskGuideMemberDialog.vue';
import type { DeUserSummary } from '@/types/workbench';
import * as workbenchMetaApi from '@/api/workbenchMeta';
import type { DeDataSourceSummary } from '@/api/dataSources';
import * as dataSourcesApi from '@/api/dataSources';
import linliLogoUrl from '@/assets/linli-logo-blue.png';
import { APP_BRAND_TITLE } from '@/config/brand';
import SidebarBrand from '@/components/shared/SidebarBrand.vue';
import SidebarToggleButton from '@/components/shared/SidebarToggleButton.vue';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { useWorkbenchUiStore } from '@/store/workbenchUi';
import type {
  ComposerAttachment,
  DeAgentCatalogItem,
  DeManagerCatalogItem,
  DeRiskMonitorMode
} from '@/types/workbench';

const router = useRouter();
const route = useRoute();
const eventStore = useWorkbenchEventStore();
const ui = useWorkbenchUiStore();
const managers = ref<DeManagerCatalogItem[]>([]);
const agents = ref<DeAgentCatalogItem[]>([]);
const selectedManagerId = ref('');
const selectedIds = ref<string[]>([]);
const description = ref('');
const attachments = ref<ComposerAttachment[]>([]);
const submitting = ref(false);
const loadingAgents = ref(false);
const guideCompact = ref(false);
const businessDataEnabled = ref(false);
const selectedDataSourceId = ref('');
const selectedDataSourceName = ref('');
const selectedParticipants = ref<DeUserSummary[]>([]);
const memberDialogVisible = ref(false);
const riskMonitorMode = ref<DeRiskMonitorMode>('strict');
const autoProceedEnabled = ref(false);

const pendingUploads = computed(
  () => attachments.value.filter((item) => item.status === 'uploading').length
);

const canSend = computed(
  () =>
    description.value.trim().length > 0 &&
    selectedManagerId.value.length > 0 &&
    selectedIds.value.length > 0 &&
    pendingUploads.value === 0
);

function createLocalKey() {
  return `att-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function formatAttachmentSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.floor(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

onMounted(async () => {
  loadingAgents.value = true;
  try {
    try {
      const caps = await workbenchMetaApi.getWorkbenchCapabilities();
      businessDataEnabled.value = caps.businessData;
    } catch {
      businessDataEnabled.value = false;
    }
    const [loadedManagers, loadedAgents] = await Promise.all([
      managersApi.listManagers(),
      agentsApi.listAgents()
    ]);
    managers.value = loadedManagers;
    agents.value = loadedAgents;
    attachments.value = await eventStore.fetchGuideStagedAttachments();
    await consumePickDataSourceQuery();
  } catch (e) {
    console.warn('加载 Manager / 数字员工目录失败', e);
    ElMessage.error('加载 Manager 与数字员工目录失败，请检查后端连接');
  } finally {
    loadingAgents.value = false;
  }
});

function onListScroll(e: Event) {
  guideCompact.value = (e.currentTarget as HTMLElement).scrollTop > 8;
}

function selectManager(id: string) {
  const manager = managers.value.find((m) => m.id === id);
  if (!manager?.selectable) return;
  selectedManagerId.value = id;
}

function toggleAgent(id: string) {
  const agent = agents.value.find((a) => a.id === id);
  if (!agent?.selectable) return;
  const idx = selectedIds.value.indexOf(id);
  if (idx >= 0) {
    selectedIds.value = selectedIds.value.filter((x) => x !== id);
  } else {
    selectedIds.value = [...selectedIds.value, id];
  }
}

async function uploadFile(file: File, existingKey?: string) {
  const localKey = existingKey ?? createLocalKey();
  const attachment: ComposerAttachment = {
    localKey,
    fileName: file.name,
    size: formatAttachmentSize(file.size),
    status: 'uploading',
    progress: 0
  };
  const others = attachments.value.filter((item) => item.localKey !== localKey);
  attachments.value = [...others, attachment];

  try {
    const uploaded = await eventStore.uploadGuideAttachment(file, (progress) => {
      attachments.value = attachments.value.map((item) =>
        item.localKey === localKey ? { ...item, progress } : item
      );
    });
    attachments.value = attachments.value.map((item) =>
      item.localKey === localKey
        ? { ...item, status: 'done', progress: 100, fileId: uploaded.id }
        : item
    );
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '上传失败';
    attachments.value = attachments.value.map((item) =>
      item.localKey === localKey ? { ...item, status: 'error', errorMessage: msg } : item
    );
  }
}

async function onPickFiles(files: File[]) {
  for (const file of files) {
    await uploadFile(file);
  }
}

async function removeAttachment(attachment: ComposerAttachment) {
  if (attachment.status === 'uploading') return;

  if (attachment.fileId) {
    try {
      await eventStore.removeGuideAttachment(attachment.fileId);
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '移除失败';
      ElMessage.error(msg);
      return;
    }
  }

  attachments.value = attachments.value.filter((item) => item.localKey !== attachment.localKey);
}

async function retryAttachment(attachment: ComposerAttachment) {
  const fileInput = document.createElement('input');
  fileInput.type = 'file';
  fileInput.onchange = async () => {
    const file = fileInput.files?.[0];
    if (!file) return;
    await uploadFile(file, attachment.localKey);
  };
  fileInput.click();
}

function onDataSourceSelected(source: DeDataSourceSummary | null) {
  if (!source) return;
  selectedDataSourceName.value = source.name;
}

function onClearDataSource() {
  selectedDataSourceId.value = '';
  selectedDataSourceName.value = '';
}

async function applyPickedDataSource(id: string) {
  try {
    const source = await dataSourcesApi.getDataSource(id);
    selectedDataSourceId.value = source.id;
    selectedDataSourceName.value = source.name;
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '加载业务库失败';
    ElMessage.warning(msg);
  }
}

async function consumePickDataSourceQuery() {
  const raw = route.query.pickDataSourceId;
  const id = typeof raw === 'string' ? raw : '';
  if (!id) return;
  await applyPickedDataSource(id);
  const nextQuery = { ...route.query };
  delete nextQuery.pickDataSourceId;
  await router.replace({ name: 'TaskGuide', query: nextQuery });
}

watch(
  () => route.query.pickDataSourceId,
  (raw) => {
    if (typeof raw === 'string' && raw) {
      void consumePickDataSourceQuery();
    }
  }
);

function removeParticipant(userId: number) {
  selectedParticipants.value = selectedParticipants.value.filter((u) => u.userId !== userId);
}

function onMembersConfirmed(users: DeUserSummary[]) {
  selectedParticipants.value = users;
}

async function onSend() {
  if (!canSend.value || submitting.value) return;
  submitting.value = true;
  try {
    const id = await eventStore.submitTaskFromGuide({
      managerId: selectedManagerId.value,
      agentIds: selectedIds.value,
      description: description.value.trim(),
      dataSourceId: selectedDataSourceId.value || undefined,
      participantUserIds: selectedParticipants.value.map((u) => u.userId),
      riskMonitorMode: riskMonitorMode.value,
      autoProceedEnabled: autoProceedEnabled.value
    });
    selectedManagerId.value = '';
    selectedIds.value = [];
    selectedDataSourceId.value = '';
    selectedDataSourceName.value = '';
    selectedParticipants.value = [];
    riskMonitorMode.value = 'strict';
    autoProceedEnabled.value = false;
    description.value = '';
    attachments.value = [];
    await router.push({ name: 'Workbench', params: { id } });
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '创建任务失败';
    ElMessage.error(msg);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <main
    class="task-guide de-enter"
    :class="{
      'task-guide--collapsed-sidebar': ui.sidebarCollapsed,
      'task-guide--compact': guideCompact
    }"
    v-loading="loadingAgents"
  >
    <div class="guide-top-spacer" aria-hidden="true" />

    <header
      class="guide-header"
      :class="{ 'guide-header--collapsed-sidebar': ui.sidebarCollapsed }"
    >
      <div class="guide-title-row">
        <template v-if="ui.sidebarCollapsed">
          <SidebarBrand compact />
          <SidebarToggleButton mode="expand" />
        </template>
        <span v-if="!ui.sidebarCollapsed" class="guide-title-mark" aria-hidden="true">
          <img :src="linliLogoUrl" alt="" />
        </span>
        <h1 class="guide-title">{{ ui.sidebarCollapsed ? '新建任务' : APP_BRAND_TITLE }}</h1>
      </div>
      <p class="guide-subtitle">
        <span>选择协作数字员工</span>
        <span>描述任务目标后发送</span>
        <span>Manager 将为你编排协作流程</span>
      </p>
    </header>

    <div class="guide-composer-wrap">
      <ul v-if="selectedParticipants.length" class="participant-chips">
        <li v-for="user in selectedParticipants" :key="user.userId" class="participant-chip">
          <el-tag closable type="info" @close="removeParticipant(user.userId)">
            {{ user.nickName }}
          </el-tag>
        </li>
      </ul>
      <TaskGuideComposer
        v-model:description="description"
        v-model:selected-data-source-id="selectedDataSourceId"
        v-model:risk-monitor-mode="riskMonitorMode"
        v-model:auto-proceed-enabled="autoProceedEnabled"
        :attachments="attachments"
        :submitting="submitting"
        :can-send="canSend"
        :business-data-enabled="businessDataEnabled"
        :selected-data-source-name="selectedDataSourceName"
        :member-count="selectedParticipants.length"
        @send="onSend"
        @pick-files="onPickFiles"
        @remove-attachment="removeAttachment"
        @retry-attachment="retryAttachment"
        @data-source-selected="onDataSourceSelected"
        @clear-data-source="onClearDataSource"
        @open-member-picker="memberDialogVisible = true"
      />
      <TaskGuideMemberDialog
        v-model:visible="memberDialogVisible"
        :selected-ids="selectedParticipants.map((u) => u.userId)"
        @confirm="onMembersConfirmed"
      />
    </div>

    <section
      class="selection-scroll"
      aria-label="Manager 与数字员工选择"
      @scroll="onListScroll"
    >
      <h2 class="section-label">选择 Manager</h2>
      <ManagerSelectGrid
        :managers="managers"
        :selected-id="selectedManagerId"
        @select="selectManager"
      />

      <h2 class="section-label">选择协作数字员工</h2>
      <p class="monitor-default-note">
        风险监控智能体默认严格审查；未手动选择也会自动加入事件。可在输入框下方切换审查模式。
      </p>
      <AgentSelectGrid
        :agents="agents"
        :selected-ids="selectedIds"
        @toggle="toggleAgent"
      />
    </section>
  </main>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.task-guide {
  --guide-hero-offset: clamp(96px, 18vh, 156px);

  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  padding: 0 var(--space-8) var(--space-6);
  overflow: hidden;
}

.task-guide--collapsed-sidebar {
  --guide-hero-offset: 24px;

  padding: 0 20px 24px;
}

.guide-top-spacer {
  flex-shrink: 0;
  height: var(--guide-hero-offset);
  transition: height var(--transition-fast);

  @media (prefers-reduced-motion: reduce) {
    transition: none;
  }
}

.task-guide--compact .guide-top-spacer {
  height: 0;
}

.guide-header {
  flex-shrink: 0;
  width: 100%;
  max-width: 960px;
  margin: 0 auto 20px;
  padding: 12px 0 8px;
  text-align: center;
}

.guide-composer-wrap {
  flex-shrink: 0;
  width: 100%;
  max-width: 960px;
  margin: 0 auto var(--space-6);
}

.participant-chips {
  list-style: none;
  margin: 0 0 var(--space-3);
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.participant-chip {
  margin: 0;
}

.guide-title-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
}

.guide-title-mark {
  width: clamp(48px, 4.6vw, 66px);
  height: clamp(48px, 4.6vw, 66px);
  border: 1px solid var(--color-primary-border);
  border-radius: 18px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background:
    linear-gradient(180deg, rgb(255 255 255 / 0.92), rgb(239 246 255 / 0.78)),
    var(--color-primary-soft);
  box-shadow: 0 10px 24px rgb(31 111 255 / 0.14), inset 0 1px 0 rgb(255 255 255 / 0.9);
  color: var(--color-primary);
  overflow: hidden;

  img {
    width: 78%;
    height: 78%;
    display: block;
    object-fit: contain;
  }
}

.guide-header--collapsed-sidebar {
  text-align: left;

  .guide-title-row {
    justify-content: flex-start;
  }
}

.guide-title {
  margin: 0 0 8px;
  font-family: var(--font-display);
  font-size: clamp(28px, 2.6vw, 40px);
  line-height: 1.1;
  font-weight: 800;
  color: var(--color-text);
  letter-spacing: 0;
  text-shadow: 0 8px 24px rgb(15 23 42 / 0.08);
}

.guide-header--collapsed-sidebar .guide-title {
  margin-bottom: 0;
  font-size: 18px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.guide-subtitle {
  width: fit-content;
  max-width: 100%;
  margin: 8px auto 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 6px 12px;
  border: 1px solid color-mix(in srgb, var(--color-primary-border) 58%, transparent);
  border-radius: var(--radius-pill);
  background: rgb(255 255 255 / 0.54);
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.72);
  font-size: 13px;
  line-height: 1.5;
  color: var(--color-text-secondary);

  span {
    display: inline-flex;
    align-items: center;
    white-space: nowrap;

    & + span::before {
      content: '';
      width: 4px;
      height: 4px;
      margin-right: 10px;
      border-radius: 50%;
      background: var(--color-primary);
      box-shadow: 0 0 0 3px var(--color-primary-soft);
    }
  }
}

@media (max-width: 1180px) {
  .guide-subtitle {
    flex-wrap: wrap;
    row-gap: 4px;
    border-radius: var(--radius-lg);

    span {
      white-space: normal;
    }
  }
}

.selection-scroll {
  width: 100%;
  max-width: 980px;
  margin: 0 auto;
  flex: 1;
  min-height: 0;
  padding: 0 2px 16px;
  overflow-x: hidden;
  overflow-y: auto;
  @include scroll-panel;
  scrollbar-width: none;

  &::-webkit-scrollbar {
    display: none;
  }
}

.section-label {
  margin: var(--space-5) 0 var(--space-3);
  font-family: var(--font-display);
  font-size: var(--de-font-md);
  font-weight: 600;
  color: var(--color-text);
  flex-shrink: 0;
}

.section-label:first-of-type {
  margin-top: 0;
}

.section-label + .agent-grid-wrap {
  margin-top: 16px;
}

.section-label:nth-of-type(2) {
  margin-top: var(--space-5);
}

.monitor-default-note {
  margin: -4px 0 12px;
  font-size: var(--de-font-xs);
  color: var(--color-text-secondary);
}
</style>
