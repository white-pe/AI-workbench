<script setup lang="ts">
import type { DeDashboardHumanInLoopSnapshot } from '@/types/dashboard';
import HumanInLoopPendingKpis from '@/components/dashboard/human-in-loop/HumanInLoopPendingKpis.vue';
import HumanInLoopPendingBreakdown from '@/components/dashboard/human-in-loop/HumanInLoopPendingBreakdown.vue';
import HumanInLoopResolutionDuration from '@/components/dashboard/human-in-loop/HumanInLoopResolutionDuration.vue';
import HumanInLoopBacklogTrend from '@/components/dashboard/human-in-loop/HumanInLoopBacklogTrend.vue';
import HumanInLoopGuidanceAudit from '@/components/dashboard/human-in-loop/HumanInLoopGuidanceAudit.vue';
import HumanInLoopCollaboration from '@/components/dashboard/human-in-loop/HumanInLoopCollaboration.vue';

defineProps<{
  snapshot: DeDashboardHumanInLoopSnapshot;
}>();
</script>

<template>
  <div class="human-in-loop-body">
    <section class="overview-section">
      <h2 class="overview-section__title">待办概览</h2>
      <HumanInLoopPendingKpis
        :totals="snapshot.pendingTotals"
        :scope-event-count="snapshot.scopeEventCount"
        :overdue-hours="snapshot.overdueHours"
      />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">待办分布</h2>
      <HumanInLoopPendingBreakdown :breakdown="snapshot.pendingBreakdown" />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">处理效率</h2>
      <div class="hitl-efficiency-grid">
        <HumanInLoopResolutionDuration :duration="snapshot.resolutionDuration" />
        <HumanInLoopBacklogTrend :trend="snapshot.pendingBacklogTrend" />
      </div>
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">协同与引导</h2>
      <div class="digital-workers-collab">
        <HumanInLoopCollaboration
          :collaboration="snapshot.collaboration"
          :scope-event-count="snapshot.scopeEventCount"
        />
        <HumanInLoopGuidanceAudit
          :user-guidance="snapshot.userGuidance"
          :human-confirmation="snapshot.humanConfirmation"
        />
      </div>
    </section>
  </div>
</template>
