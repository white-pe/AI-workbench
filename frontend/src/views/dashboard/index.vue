<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { useScrollBoundaryLock } from '@/utils/useScrollBoundaryLock';
import { DataAnalysis, RefreshRight } from '@element-plus/icons-vue';
import {
  getDashboardDigitalWorkersSnapshot,
  getDashboardHumanInLoopSnapshot,
  getDashboardCollaborationFilesSnapshot,
  getDashboardRiskComplianceSnapshot,
  getDashboardOverviewSnapshot,
  getDashboardWorkflowExecutionSnapshot
} from '@/api/dashboard';
import type {
  DeDashboardDigitalWorkersSnapshot,
  DeDashboardHumanInLoopSnapshot,
  DeDashboardCollaborationFilesSnapshot,
  DeDashboardRiskComplianceSnapshot,
  DeDashboardOverviewSnapshot,
  DeDashboardWorkflowExecutionSnapshot
} from '@/types/dashboard';
import DigitalWorkersTab from '@/views/dashboard/DigitalWorkersTab.vue';
import HumanInLoopTab from '@/views/dashboard/HumanInLoopTab.vue';
import CollaborationFilesTab from '@/views/dashboard/CollaborationFilesTab.vue';
import RiskComplianceTab from '@/views/dashboard/RiskComplianceTab.vue';
import WorkflowExecutionTab from '@/views/dashboard/WorkflowExecutionTab.vue';
import SidebarBrand from '@/components/shared/SidebarBrand.vue';
import SidebarToggleButton from '@/components/shared/SidebarToggleButton.vue';
import DashboardOverviewBreakdownList from '@/components/dashboard/overview/DashboardOverviewBreakdownList.vue';
import DashboardOverviewDuration from '@/components/dashboard/overview/DashboardOverviewDuration.vue';
import DashboardOverviewFolderStats from '@/components/dashboard/overview/DashboardOverviewFolderStats.vue';
import DashboardOverviewFunnel from '@/components/dashboard/overview/DashboardOverviewFunnel.vue';
import DashboardOverviewKpis from '@/components/dashboard/overview/DashboardOverviewKpis.vue';
import DashboardOverviewLifecycle from '@/components/dashboard/overview/DashboardOverviewLifecycle.vue';
import DashboardOverviewSecondaryKpis from '@/components/dashboard/overview/DashboardOverviewSecondaryKpis.vue';
import DashboardOverviewTrends from '@/components/dashboard/overview/DashboardOverviewTrends.vue';
import DashboardOverviewWindowSummary from '@/components/dashboard/overview/DashboardOverviewWindowSummary.vue';
import { useWorkbenchUiStore } from '@/store/workbenchUi';

type DashboardTabId =
  | 'event_overview'
  | 'workflow_execution'
  | 'digital_workers'
  | 'human_in_loop'
  | 'risk_compliance'
  | 'collaboration_files';

interface DashboardTabItem {
  id: DashboardTabId;
  label: string;
  enabled: boolean;
}

const tabs: DashboardTabItem[] = [
  { id: 'event_overview', label: '任务总览', enabled: true },
  { id: 'workflow_execution', label: '工作流程', enabled: true },
  { id: 'digital_workers', label: '数字员工', enabled: true },
  { id: 'human_in_loop', label: '人机协同', enabled: true },
  { id: 'risk_compliance', label: '风险合规', enabled: true },
  { id: 'collaboration_files', label: '协作与文件', enabled: true }
];

const currentTab = ref<DashboardTabId>('event_overview');
const loading = ref(false);
const loadError = ref('');
const snapshot = ref<DeDashboardOverviewSnapshot | null>(null);
const workflowSnapshot = ref<DeDashboardWorkflowExecutionSnapshot | null>(null);
const workflowLoadError = ref('');
const digitalWorkersSnapshot = ref<DeDashboardDigitalWorkersSnapshot | null>(null);
const digitalWorkersLoadError = ref('');
const humanInLoopSnapshot = ref<DeDashboardHumanInLoopSnapshot | null>(null);
const humanInLoopLoadError = ref('');
const riskComplianceSnapshot = ref<DeDashboardRiskComplianceSnapshot | null>(null);
const riskComplianceLoadError = ref('');
const collaborationFilesSnapshot = ref<DeDashboardCollaborationFilesSnapshot | null>(null);
const collaborationFilesLoadError = ref('');
const ui = useWorkbenchUiStore();

const generatedAtText = computed(() => {
  if (currentTab.value === 'workflow_execution') {
    return workflowSnapshot.value?.generatedAt ?? '—';
  }
  if (currentTab.value === 'digital_workers') {
    return digitalWorkersSnapshot.value?.generatedAt ?? '—';
  }
  if (currentTab.value === 'human_in_loop') {
    return humanInLoopSnapshot.value?.generatedAt ?? '—';
  }
  if (currentTab.value === 'risk_compliance') {
    return riskComplianceSnapshot.value?.generatedAt ?? '—';
  }
  if (currentTab.value === 'collaboration_files') {
    return collaborationFilesSnapshot.value?.generatedAt ?? '—';
  }
  return snapshot.value?.generatedAt ?? '—';
});
const isEmpty = computed(() => {
  if (currentTab.value === 'workflow_execution') {
    return (workflowSnapshot.value?.runStats.total ?? 0) === 0;
  }
  if (currentTab.value === 'digital_workers') {
    return (digitalWorkersSnapshot.value?.catalog.totalAgents ?? 0) === 0;
  }
  if (currentTab.value === 'human_in_loop') {
    return (humanInLoopSnapshot.value?.scopeEventCount ?? 0) === 0;
  }
  if (currentTab.value === 'risk_compliance') {
    return (
      (riskComplianceSnapshot.value?.scopeEventCount ?? 0) === 0 &&
      (riskComplianceSnapshot.value?.assessmentTotals.total ?? 0) === 0
    );
  }
  if (currentTab.value === 'collaboration_files') {
    const data = collaborationFilesSnapshot.value;
    if (!data) return true;
    return (
      data.scopeEventCount === 0 &&
      data.messageTotals.totalCount === 0 &&
      data.fileTotals.fileCount === 0 &&
      data.notificationStats.totalCount === 0
    );
  }
  return (snapshot.value?.totals.total ?? 0) <= 0;
});
const activeLoadError = computed(() => {
  if (currentTab.value === 'workflow_execution') return workflowLoadError.value;
  if (currentTab.value === 'digital_workers') return digitalWorkersLoadError.value;
  if (currentTab.value === 'human_in_loop') return humanInLoopLoadError.value;
  if (currentTab.value === 'risk_compliance') return riskComplianceLoadError.value;
  if (currentTab.value === 'collaboration_files') return collaborationFilesLoadError.value;
  return loadError.value;
});

const dashboardContentRef = ref<HTMLElement | null>(null);
const lifecycleMeasureRef = ref<HTMLElement | null>(null);
const trendsPanelHeight = ref<number | null>(null);
let lifecycleResizeObserver: ResizeObserver | null = null;

useScrollBoundaryLock(dashboardContentRef, { chain: true });

function syncTrendsPanelHeight() {
  const el = lifecycleMeasureRef.value;
  trendsPanelHeight.value = el ? el.offsetHeight : null;
}

function bindLifecycleMeasure() {
  lifecycleResizeObserver?.disconnect();
  lifecycleResizeObserver = null;
  const el = lifecycleMeasureRef.value;
  if (!el) {
    trendsPanelHeight.value = null;
    return;
  }
  lifecycleResizeObserver = new ResizeObserver(() => syncTrendsPanelHeight());
  lifecycleResizeObserver.observe(el);
  syncTrendsPanelHeight();
}

async function loadOverview() {
  loading.value = true;
  loadError.value = '';
  try {
    snapshot.value = await getDashboardOverviewSnapshot();
  } catch (error) {
    console.warn('加载数据看板总览失败', error);
    loadError.value = '数据暂不可用，请稍后重试。';
  } finally {
    loading.value = false;
  }
}

async function loadWorkflowExecution() {
  loading.value = true;
  workflowLoadError.value = '';
  try {
    workflowSnapshot.value = await getDashboardWorkflowExecutionSnapshot();
  } catch (error) {
    console.warn('加载工作流程看板失败', error);
    workflowLoadError.value = '数据暂不可用，请稍后重试。';
  } finally {
    loading.value = false;
  }
}

async function loadDigitalWorkers() {
  loading.value = true;
  digitalWorkersLoadError.value = '';
  try {
    digitalWorkersSnapshot.value = await getDashboardDigitalWorkersSnapshot();
  } catch (error) {
    console.warn('加载数字员工看板失败', error);
    digitalWorkersLoadError.value = '数据暂不可用，请稍后重试。';
  } finally {
    loading.value = false;
  }
}

async function loadHumanInLoop() {
  loading.value = true;
  humanInLoopLoadError.value = '';
  try {
    humanInLoopSnapshot.value = await getDashboardHumanInLoopSnapshot();
  } catch (error) {
    console.warn('加载人机协同看板失败', error);
    humanInLoopLoadError.value = '数据暂不可用，请稍后重试。';
  } finally {
    loading.value = false;
  }
}

async function loadRiskCompliance() {
  loading.value = true;
  riskComplianceLoadError.value = '';
  try {
    riskComplianceSnapshot.value = await getDashboardRiskComplianceSnapshot();
  } catch (error) {
    console.warn('加载风险合规看板失败', error);
    riskComplianceLoadError.value = '数据暂不可用，请稍后重试。';
  } finally {
    loading.value = false;
  }
}

async function loadCollaborationFiles() {
  loading.value = true;
  collaborationFilesLoadError.value = '';
  try {
    collaborationFilesSnapshot.value = await getDashboardCollaborationFilesSnapshot();
  } catch (error) {
    console.warn('加载协作与文件看板失败', error);
    collaborationFilesLoadError.value = '数据暂不可用，请稍后重试。';
  } finally {
    loading.value = false;
  }
}

function refreshCurrentTab() {
  if (currentTab.value === 'workflow_execution') {
    void loadWorkflowExecution();
  } else if (currentTab.value === 'digital_workers') {
    void loadDigitalWorkers();
  } else if (currentTab.value === 'human_in_loop') {
    void loadHumanInLoop();
  } else if (currentTab.value === 'risk_compliance') {
    void loadRiskCompliance();
  } else if (currentTab.value === 'collaboration_files') {
    void loadCollaborationFiles();
  } else if (currentTab.value === 'event_overview') {
    void loadOverview();
  }
}

function onTabClick(tab: DashboardTabItem) {
  if (!tab.enabled) return;
  currentTab.value = tab.id;
}

onMounted(() => {
  void loadOverview();
});

watch(currentTab, (tab) => {
  if (tab === 'workflow_execution' && workflowSnapshot.value == null && !loading.value) {
    void loadWorkflowExecution();
  }
  if (tab === 'digital_workers' && digitalWorkersSnapshot.value == null && !loading.value) {
    void loadDigitalWorkers();
  }
  if (tab === 'human_in_loop' && humanInLoopSnapshot.value == null && !loading.value) {
    void loadHumanInLoop();
  }
  if (tab === 'risk_compliance' && riskComplianceSnapshot.value == null && !loading.value) {
    void loadRiskCompliance();
  }
  if (tab === 'collaboration_files' && collaborationFilesSnapshot.value == null && !loading.value) {
    void loadCollaborationFiles();
  }
});

watch(
  () => [snapshot.value, loading.value] as const,
  ([data, isLoading]) => {
    if (data && !isLoading) {
      void nextTick(bindLifecycleMeasure);
    }
  }
);

onUnmounted(() => {
  lifecycleResizeObserver?.disconnect();
});
</script>

<template>
  <section class="dashboard-page de-col-full de-page-atmosphere de-enter">
    <header class="dashboard-header de-header-bar">
      <div class="dashboard-header__meta" :class="{ 'is-collapsed-sidebar': ui.sidebarCollapsed }">
        <div class="dashboard-header__meta-main">
          <div v-if="ui.sidebarCollapsed" class="dashboard-header__brand-row">
            <SidebarBrand compact />
            <SidebarToggleButton mode="expand" />
          </div>
          <div class="dashboard-header__text-block">
            <h1
              class="dashboard-header__title"
              :class="{ 'is-collapsed-sidebar': ui.sidebarCollapsed }"
            >
              数据看板
            </h1>
            <p class="dashboard-header__subtitle">当前账号可见任务 · 最近更新 {{ generatedAtText }}</p>
          </div>
        </div>
      </div>
      <div class="dashboard-header__actions">
        <el-button
          class="dashboard-refresh-btn"
          :icon="RefreshRight"
          text
          :loading="loading"
          @click="refreshCurrentTab"
        >
          刷新
        </el-button>
        <div class="dashboard-tabs-scroll">
          <div class="dashboard-tabs" role="tablist" aria-label="数据看板标签">
            <div class="dashboard-tabs__track">
              <button
                v-for="tab in tabs"
                :key="tab.id"
                type="button"
                class="dashboard-tab"
                :class="{
                  'is-active': currentTab === tab.id,
                  'is-disabled': !tab.enabled
                }"
                role="tab"
                :aria-selected="currentTab === tab.id"
                :disabled="!tab.enabled"
                :title="tab.enabled ? tab.label : `${tab.label}（即将开放）`"
                @click="onTabClick(tab)"
              >
                {{ tab.label }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </header>

    <div ref="dashboardContentRef" class="dashboard-content">
      <div v-if="currentTab === 'collaboration_files'" class="dashboard-body">
        <div v-if="activeLoadError" class="dashboard-alert">{{ activeLoadError }}</div>
        <div v-else-if="loading" class="dashboard-skeleton">
          <el-skeleton animated :rows="8" />
        </div>
        <div v-else-if="!collaborationFilesSnapshot || isEmpty" class="overview-empty dashboard-state">
          <span class="overview-empty__icon" aria-hidden="true">
            <el-icon :size="22"><DataAnalysis /></el-icon>
          </span>
          <p class="overview-empty__title">暂无协作与文件数据</p>
          <p class="overview-empty__hint">任务产生消息、文件或通知后将在此展示统计指标。</p>
        </div>
        <CollaborationFilesTab v-else :snapshot="collaborationFilesSnapshot" />
      </div>

      <div v-else-if="currentTab === 'risk_compliance'" class="dashboard-body">
        <div v-if="activeLoadError" class="dashboard-alert">{{ activeLoadError }}</div>
        <div v-else-if="loading" class="dashboard-skeleton">
          <el-skeleton animated :rows="8" />
        </div>
        <div v-else-if="!riskComplianceSnapshot || isEmpty" class="overview-empty dashboard-state">
          <span class="overview-empty__icon" aria-hidden="true">
            <el-icon :size="22"><DataAnalysis /></el-icon>
          </span>
          <p class="overview-empty__title">暂无风险合规数据</p>
          <p class="overview-empty__hint">任务产生风险监控评估留痕后，将在此展示统计指标。</p>
        </div>
        <RiskComplianceTab v-else :snapshot="riskComplianceSnapshot" />
      </div>

      <div v-else-if="currentTab === 'human_in_loop'" class="dashboard-body">
        <div v-if="activeLoadError" class="dashboard-alert">{{ activeLoadError }}</div>
        <div v-else-if="loading" class="dashboard-skeleton">
          <el-skeleton animated :rows="8" />
        </div>
        <div v-else-if="!humanInLoopSnapshot || isEmpty" class="overview-empty dashboard-state">
          <span class="overview-empty__icon" aria-hidden="true">
            <el-icon :size="22"><DataAnalysis /></el-icon>
          </span>
          <p class="overview-empty__title">暂无任务数据</p>
          <p class="overview-empty__hint">创建任务并产生人机协同记录后，将在此展示统计指标。</p>
        </div>
        <HumanInLoopTab v-else :snapshot="humanInLoopSnapshot" />
      </div>

      <div v-else-if="currentTab === 'digital_workers'" class="dashboard-body">
        <div v-if="activeLoadError" class="dashboard-alert">{{ activeLoadError }}</div>
        <div v-else-if="loading" class="dashboard-skeleton">
          <el-skeleton animated :rows="8" />
        </div>
        <div v-else-if="!digitalWorkersSnapshot || isEmpty" class="overview-empty dashboard-state">
          <span class="overview-empty__icon" aria-hidden="true">
            <el-icon :size="22"><DataAnalysis /></el-icon>
          </span>
          <p class="overview-empty__title">暂无数字员工数据</p>
          <p class="overview-empty__hint">请确认 agents 目录已配置或 CoPaw 已同步。</p>
        </div>
        <DigitalWorkersTab v-else :snapshot="digitalWorkersSnapshot" />
      </div>

      <div v-else-if="currentTab === 'workflow_execution'" class="dashboard-body">
        <div v-if="activeLoadError" class="dashboard-alert">{{ activeLoadError }}</div>
        <div v-else-if="loading" class="dashboard-skeleton">
          <el-skeleton animated :rows="8" />
        </div>
        <div v-else-if="!workflowSnapshot || isEmpty" class="overview-empty dashboard-state">
          <span class="overview-empty__icon" aria-hidden="true">
            <el-icon :size="22"><DataAnalysis /></el-icon>
          </span>
          <p class="overview-empty__title">暂无流程执行数据</p>
          <p class="overview-empty__hint">任务产生流程执行与节点记录后，将在此展示统计指标。</p>
        </div>
        <WorkflowExecutionTab v-else :snapshot="workflowSnapshot" />
      </div>

      <div v-else class="dashboard-body">
        <div v-if="activeLoadError" class="dashboard-alert">{{ activeLoadError }}</div>
        <div v-else-if="loading" class="dashboard-skeleton">
          <el-skeleton animated :rows="0">
            <template #template>
              <div class="skeleton-kpis">
                <el-skeleton-item v-for="i in 6" :key="i" variant="rect" class="skeleton-kpi" />
              </div>
              <div class="skeleton-grid">
                <el-skeleton-item variant="rect" class="skeleton-panel" />
                <el-skeleton-item variant="rect" class="skeleton-panel" />
              </div>
            </template>
          </el-skeleton>
        </div>
        <div v-else-if="!snapshot || isEmpty" class="overview-empty dashboard-state">
          <span class="overview-empty__icon" aria-hidden="true">
            <el-icon :size="22"><DataAnalysis /></el-icon>
          </span>
          <p class="overview-empty__title">暂无任务数据</p>
          <p class="overview-empty__hint">创建任务并提交后，将在此展示统计指标。</p>
        </div>
        <template v-else>
          <section class="overview-section overview-section--metrics" aria-labelledby="overview-metrics">
            <h2 id="overview-metrics" class="overview-section__title">核心指标</h2>
            <DashboardOverviewKpis :totals="snapshot.totals" />
            <DashboardOverviewSecondaryKpis :totals="snapshot.totals" />
          </section>

          <section class="overview-section" aria-labelledby="overview-distribution">
            <h2 id="overview-distribution" class="overview-section__title">分布与趋势</h2>
            <div class="dashboard-main-grid">
              <div ref="lifecycleMeasureRef" class="dashboard-main-grid__lifecycle">
                <DashboardOverviewLifecycle
                  class="dash-card overview-panel"
                  :items="snapshot.lifecycleBreakdown"
                  :total="snapshot.totals.total"
                />
              </div>
              <DashboardOverviewTrends
                class="dash-card overview-panel dashboard-main-grid__trends"
                :style="trendsPanelHeight != null ? { height: `${trendsPanelHeight}px` } : undefined"
                :trends="snapshot.trends"
              />
            </div>
            <DashboardOverviewWindowSummary
              class="dash-card overview-panel"
              :time-window="snapshot.timeWindow"
            />
          </section>

          <section class="overview-section" aria-labelledby="overview-efficiency">
            <h2 id="overview-efficiency" class="overview-section__title">转化与效率</h2>
            <div class="dashboard-secondary-grid dashboard-secondary-grid--stretch">
              <div class="dashboard-secondary-grid__funnel">
                <DashboardOverviewFunnel
                  class="dash-card overview-panel"
                  :steps="snapshot.funnel"
                  :total="snapshot.totals.total"
                />
              </div>
              <div class="dashboard-side-stack">
                <DashboardOverviewDuration
                  class="dash-card overview-panel dashboard-side-stack__panel--fixed"
                  :duration="snapshot.duration"
                />
                <DashboardOverviewFolderStats
                  class="dash-card overview-panel dashboard-side-stack__panel--grow"
                  :stats="snapshot.folderOrganization"
                />
              </div>
            </div>
          </section>

          <section class="overview-section" aria-labelledby="overview-breakdown">
            <h2 id="overview-breakdown" class="overview-section__title">维度分布</h2>
            <div class="dashboard-breakdown-grid">
              <DashboardOverviewBreakdownList
                class="dash-card overview-panel"
                title="创建人 Top"
                hint="按任务创建者统计"
                :items="snapshot.topCreators"
              />
              <DashboardOverviewBreakdownList
                class="dash-card overview-panel"
                title="数据源分布"
                :items="snapshot.dataSourceBreakdown"
              />
              <DashboardOverviewBreakdownList
                class="dash-card overview-panel"
                title="Manager 分布"
                :items="snapshot.managerBreakdown"
              />
            </div>
          </section>
        </template>
      </div>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;
@use '@/styles/dashboard-overview' as overview;

.dashboard-page {
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.dashboard-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--de-space-4);
  padding: var(--de-space-4) var(--de-space-6);
}

.dashboard-header__meta {
  flex: 0 1 auto;
  min-width: 0;
  overflow: hidden;
}

.dashboard-header__meta-main {
  display: flex;
  align-items: center;
  gap: var(--de-space-3);
  min-width: 0;
}

.dashboard-header__brand-row {
  display: flex;
  align-items: center;
  gap: var(--de-space-2);
  flex-shrink: 0;
}

.dashboard-header__text-block {
  min-width: 0;
}

.dashboard-header__title {
  margin: 0;
  font-family: var(--de-font-display);
  font-size: var(--de-font-lg);
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--de-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dashboard-header__title.is-collapsed-sidebar {
  font-size: var(--de-font-md);
}

.dashboard-header__subtitle {
  margin: 4px 0 0;
  font-size: var(--de-font-sm);
  line-height: var(--de-leading-normal);
  color: var(--de-text-muted);
  font-variant-numeric: tabular-nums;
}

.dashboard-header__actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex: 0 0 auto;
  gap: var(--de-space-3);
  margin-left: auto;
}

.dashboard-tabs-scroll {
  flex: 0 1 auto;
  max-width: min(100%, 720px);
  overflow-x: auto;
  overflow-y: hidden;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: thin;
}

.dashboard-tabs {
  display: inline-flex;
  min-width: min(100%, max-content);
}

.dashboard-tabs__track {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border-radius: var(--de-radius-pill);
  background: var(--de-surface-2);
  border: 1px solid var(--de-border);
}

.dashboard-refresh-btn {
  flex-shrink: 0;
}

.dashboard-tab {
  flex-shrink: 0;
  height: 32px;
  border: none;
  border-radius: var(--de-radius-pill);
  background: transparent;
  padding: 0 14px;
  font-size: var(--de-font-sm);
  font-weight: 600;
  color: var(--de-text-secondary);
  cursor: pointer;
  white-space: nowrap;
  transition:
    background var(--de-transition-base),
    color var(--de-transition-base),
    box-shadow var(--de-transition-base),
    border-color var(--de-transition-base);

  &:hover:not(:disabled):not(.is-active) {
    color: var(--de-text);
    background: var(--de-bg-elevated);
  }

  &:focus-visible {
    @include focus-ring;
  }

  &.is-active {
    color: var(--de-primary);
    background: var(--de-bg-elevated);
    border: 1px solid var(--de-primary-border);
    box-shadow: var(--de-shadow-sm), var(--de-shadow-inset);
  }

  &.is-disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }
}

.dashboard-content {
  flex: 1;
  min-height: 0;
  overflow: auto;
  @include scroll-panel;
  padding: var(--de-space-5) var(--de-space-6);
}

.dashboard-body {
  display: flex;
  flex-direction: column;
  gap: var(--de-space-6);
  max-width: 1600px;
  margin-inline: auto;
  width: 100%;
}

.dashboard-body > .overview-section {
  @include de-enter;

  @for $i from 1 through 4 {
    &:nth-child(#{$i}) {
      animation-delay: #{($i - 1) * 45}ms;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    animation-delay: 0ms !important;
  }
}

.dashboard-main-grid__lifecycle {
  min-width: 0;
}

.dashboard-main-grid__trends {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  box-sizing: border-box;
}

.dashboard-secondary-grid__funnel {
  min-width: 0;
  min-height: 0;
  display: flex;

  > :deep(*) {
    flex: 1 1 auto;
    width: 100%;
    min-height: 0;
  }
}

.dashboard-side-stack__panel--fixed {
  flex: 0 0 auto;
  box-sizing: border-box;
}

.dashboard-side-stack__panel--grow {
  flex: 1 1 auto;
  min-height: 148px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
}

.dashboard-state {
  @include surface-card;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 160px;
  color: var(--de-text-muted);
  font-size: var(--de-font-base);
}

.dashboard-skeleton {
  display: flex;
  flex-direction: column;
  gap: var(--de-space-4);
}

.skeleton-kpis {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: var(--de-space-3);
}

.skeleton-kpi {
  height: 88px;
  border-radius: var(--de-radius-lg);
}

.skeleton-grid {
  display: grid;
  grid-template-columns: minmax(300px, 1fr) minmax(420px, 1.35fr);
  gap: var(--de-space-4);
}

.skeleton-panel {
  height: 320px;
  border-radius: var(--de-radius-lg);
}

@media (max-width: 1400px) {
  .skeleton-kpis {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .dashboard-header {
    flex-direction: column;
    align-items: stretch;
    padding-inline: var(--de-space-4);
  }

  .dashboard-header__actions {
    margin-left: 0;
    max-width: 100%;
  }

  .dashboard-tabs-scroll {
    flex: 1 1 auto;
    max-width: none;
  }

  .dashboard-content {
    padding-inline: var(--de-space-4);
  }

  .dashboard-main-grid,
  .dashboard-secondary-grid,
  .dashboard-breakdown-grid,
  .skeleton-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .dashboard-secondary-grid {
    min-height: 0;
  }

  .dashboard-side-stack {
    height: auto;
  }

  .dashboard-side-stack__panel--grow {
    min-height: 0;
  }

  .skeleton-kpis {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 1200px) {
  .dashboard-breakdown-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (prefers-reduced-motion: reduce) {
  .dashboard-tab {
    transition: none;
  }
}
</style>
