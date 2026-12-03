<script setup lang="ts">
import type { DeDashboardHumanInLoopPendingBreakdown } from '@/types/dashboard';
import HumanInLoopBreakdownChart from '@/components/dashboard/human-in-loop/HumanInLoopBreakdownChart.vue';
import {
  labelPendingActionType,
  labelPendingSource,
  labelPendingStatus
} from '@/utils/dashboardHumanInLoop';

defineProps<{
  breakdown: DeDashboardHumanInLoopPendingBreakdown;
}>();
</script>

<template>
  <div class="dashboard-trio-grid dashboard-trio-grid--equal hitl-breakdown">
    <HumanInLoopBreakdownChart
      chart-id="status"
      title="按状态"
      :unresolved-items="breakdown.unresolved.byStatus"
      :all-items="breakdown.all.byStatus"
      :labeler="labelPendingStatus"
      empty-text="暂无待办数据"
    />
    <HumanInLoopBreakdownChart
      chart-id="action-type"
      title="按操作类型"
      :unresolved-items="breakdown.unresolved.byActionType"
      :all-items="breakdown.all.byActionType"
      :labeler="labelPendingActionType"
      empty-text="暂无待办数据"
    />
    <HumanInLoopBreakdownChart
      chart-id="source"
      title="按来源"
      :unresolved-items="breakdown.unresolved.bySource"
      :all-items="breakdown.all.bySource"
      :labeler="labelPendingSource"
      empty-text="暂无待办数据"
    />
  </div>
</template>

<style scoped lang="scss">
.hitl-breakdown {
  min-width: 0;
}
</style>
