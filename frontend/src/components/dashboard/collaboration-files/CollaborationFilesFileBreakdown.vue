<script setup lang="ts">
import type { DeDashboardOverviewBreakdownItem } from '@/types/dashboard';
import DashboardOverviewBreakdownList from '@/components/dashboard/overview/DashboardOverviewBreakdownList.vue';

defineProps<{
  extBreakdown: DeDashboardOverviewBreakdownItem[];
  sourceBreakdown: DeDashboardOverviewBreakdownItem[];
}>();
</script>

<template>
  <div class="dashboard-breakdown-grid">
    <DashboardOverviewBreakdownList
      class="dash-card overview-panel"
      title="按扩展名分布"
      hint="已入库 event_files"
      :items="extBreakdown"
      empty-text="暂无文件"
    />
    <DashboardOverviewBreakdownList
      class="dash-card overview-panel"
      title="按来源分布"
      hint="upload / artifact / generated"
      :items="sourceBreakdown"
      empty-text="暂无文件"
    />
  </div>
</template>
