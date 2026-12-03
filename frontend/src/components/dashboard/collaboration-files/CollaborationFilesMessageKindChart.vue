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
    title="消息类型分布"
    hint="不含 summary 验收总结"
    :items="items"
    empty-text="暂无消息"
  />
</template>
