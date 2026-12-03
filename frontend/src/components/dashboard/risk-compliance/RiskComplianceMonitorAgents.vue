<script setup lang="ts">
import type { DeDashboardOverviewBreakdownItem } from '@/types/dashboard';
import DashboardOverviewBreakdownList from '@/components/dashboard/overview/DashboardOverviewBreakdownList.vue';

defineProps<{
  items: DeDashboardOverviewBreakdownItem[];
}>();
</script>

<template>
  <DashboardOverviewBreakdownList
    class="dash-card overview-panel"
    title="各监控 Agent 评估次数"
    hint="按风险监控 Agent 汇总"
    :items="items"
    empty-text="暂无评估数据"
  />
</template>
