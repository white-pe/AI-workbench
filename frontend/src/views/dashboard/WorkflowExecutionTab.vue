<script setup lang="ts">
import type { DeDashboardWorkflowExecutionSnapshot } from '@/types/dashboard'
import DashboardWorkflowPlanningAudit from '@/components/dashboard/workflow/DashboardWorkflowPlanningAudit.vue'
import DashboardWorkflowNodeStates from '@/components/dashboard/workflow/DashboardWorkflowNodeStates.vue'
import DashboardWorkflowNodeFailures from '@/components/dashboard/workflow/DashboardWorkflowNodeFailures.vue'
import DashboardWorkflowNodeDuration from '@/components/dashboard/workflow/DashboardWorkflowNodeDuration.vue'
import DashboardWorkflowEdgesQuality from '@/components/dashboard/workflow/DashboardWorkflowEdgesQuality.vue'
import DashboardWorkflowAcceptance from '@/components/dashboard/workflow/DashboardWorkflowAcceptance.vue'
import DashboardWorkflowRunKpis from '@/components/dashboard/workflow/DashboardWorkflowRunKpis.vue'
import DashboardWorkflowRunStatus from '@/components/dashboard/workflow/DashboardWorkflowRunStatus.vue'
import DashboardWorkflowRunDuration from '@/components/dashboard/workflow/DashboardWorkflowRunDuration.vue'
import DashboardWorkflowRunResume from '@/components/dashboard/workflow/DashboardWorkflowRunResume.vue'

defineProps<{
  snapshot: DeDashboardWorkflowExecutionSnapshot
}>()
</script>

<template>
  <div class="workflow-body">
    <section class="overview-section">
      <h2 class="overview-section__title">流程执行</h2>
      <DashboardWorkflowRunKpis :run-stats="snapshot.runStats" />
      <div class="dashboard-trio-grid">
        <DashboardWorkflowRunStatus
          class="dash-card overview-panel"
          :status-breakdown="snapshot.runStats.statusBreakdown"
        />
        <DashboardWorkflowRunDuration
          class="dash-card overview-panel"
          :duration="snapshot.runStats.duration"
          :percentiles="snapshot.runStats.durationPercentiles"
        />
        <DashboardWorkflowRunResume
          class="dash-card overview-panel"
          :average-resume-count="snapshot.runStats.averageResumeCount"
          :high-resume-event-count="snapshot.runStats.highResumeEventCount"
        />
      </div>
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">规划与生命周期</h2>
      <DashboardWorkflowPlanningAudit
        class="dash-card overview-panel"
        :planning="snapshot.planningAndLifecycle"
      />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">节点执行</h2>
      <div class="dashboard-trio-grid dashboard-trio-grid--nodes">
        <DashboardWorkflowNodeStates
          class="dash-card overview-panel"
          :node-stats="snapshot.nodeStats"
        />
        <DashboardWorkflowNodeFailures
          class="dash-card overview-panel"
          :node-stats="snapshot.nodeStats"
        />
        <DashboardWorkflowNodeDuration
          class="dash-card overview-panel"
          :node-stats="snapshot.nodeStats"
        />
      </div>
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">边与质量</h2>
      <div class="dashboard-breakdown-grid workflow-quality-grid">
        <DashboardWorkflowEdgesQuality
          class="dash-card overview-panel"
          :quality="snapshot.edgesAndQuality"
        />
        <DashboardWorkflowAcceptance
          class="dash-card overview-panel"
          :quality="snapshot.edgesAndQuality"
        />
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.workflow-body {
  display: flex;
  flex-direction: column;
  gap: var(--de-space-6);
  max-width: 1600px;
  margin-inline: auto;
  width: 100%;
  box-sizing: border-box;
}

.workflow-quality-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

@media (max-width: 1200px) {
  .workflow-quality-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
