<script setup lang="ts">
import type { DeDashboardRiskComplianceSnapshot } from '@/types/dashboard';
import RiskComplianceAssessmentKpis from '@/components/dashboard/risk-compliance/RiskComplianceAssessmentKpis.vue';
import RiskComplianceLevelStageCharts from '@/components/dashboard/risk-compliance/RiskComplianceLevelStageCharts.vue';
import RiskComplianceTrendChart from '@/components/dashboard/risk-compliance/RiskComplianceTrendChart.vue';
import RiskComplianceLifecycleCrossTab from '@/components/dashboard/risk-compliance/RiskComplianceLifecycleCrossTab.vue';
import RiskComplianceFlowInterruption from '@/components/dashboard/risk-compliance/RiskComplianceFlowInterruption.vue';
import RiskComplianceAuditCounts from '@/components/dashboard/risk-compliance/RiskComplianceAuditCounts.vue';
import RiskComplianceMonitorAgents from '@/components/dashboard/risk-compliance/RiskComplianceMonitorAgents.vue';
import RiskComplianceRepeatEvents from '@/components/dashboard/risk-compliance/RiskComplianceRepeatEvents.vue';

defineProps<{
  snapshot: DeDashboardRiskComplianceSnapshot;
}>();
</script>

<template>
  <div class="risk-compliance-body">
    <section class="overview-section">
      <h2 class="overview-section__title">评估概览</h2>
      <RiskComplianceAssessmentKpis
        :totals="snapshot.assessmentTotals"
        :scope-event-count="snapshot.scopeEventCount"
      />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">分布与趋势</h2>
      <RiskComplianceLevelStageCharts
        :level-breakdown="snapshot.levelBreakdown"
        :stage-breakdown="snapshot.stageBreakdown"
      />
      <RiskComplianceTrendChart :trend="snapshot.riskTrend" />
      <RiskComplianceLifecycleCrossTab :cross-tab="snapshot.lifecycleCrossTab" />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">阻断与流程</h2>
      <div class="risk-blocking-duo">
        <RiskComplianceFlowInterruption :flow="snapshot.flowInterruption" />
        <RiskComplianceAuditCounts :audit="snapshot.auditCounts" />
      </div>
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">Agent 与重复评估</h2>
      <div class="risk-agent-repeat-grid">
        <RiskComplianceMonitorAgents :items="snapshot.monitorAgentBreakdown" />
        <RiskComplianceRepeatEvents :repeat="snapshot.repeatAssessment" />
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.risk-blocking-duo {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: var(--de-space-4);
  align-items: stretch;

  > * {
    min-width: 0;
    height: 100%;
  }

  @media (max-width: 1200px) {
    grid-template-columns: minmax(0, 1fr);
  }
}

.risk-agent-repeat-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--de-space-4);
  align-items: stretch;

  > * {
    min-width: 0;
    height: 100%;
  }

  @media (max-width: 1100px) {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
