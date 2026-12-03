<script setup lang="ts">
import type { DeDashboardOverviewBreakdownItem } from '@/types/dashboard';
import DashboardOverviewBreakdownList from '@/components/dashboard/overview/DashboardOverviewBreakdownList.vue';

defineProps<{
  levelBreakdown: DeDashboardOverviewBreakdownItem[];
  stageBreakdown: DeDashboardOverviewBreakdownItem[];
}>();
</script>

<template>
  <div class="dashboard-breakdown-grid">
    <DashboardOverviewBreakdownList
      class="dash-card overview-panel"
      title="风险等级分布"
      hint="按评估条数统计"
      :items="levelBreakdown"
      empty-text="暂无风险评估"
    />
    <DashboardOverviewBreakdownList
      class="dash-card overview-panel"
      title="审查阶段分布"
      hint="按风险监控触发阶段"
      :items="stageBreakdown"
      empty-text="暂无风险评估"
    />
  </div>
</template>
