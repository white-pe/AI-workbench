<script setup lang="ts">
import type { DeDashboardCollaborationFilesMessageActivity } from '@/types/dashboard';
import { formatHumanInLoopAverage } from '@/utils/dashboardHumanInLoop';

defineProps<{
  activity: DeDashboardCollaborationFilesMessageActivity;
  scopeEventCount: number;
}>();
</script>

<template>
  <section
    class="dash-card overview-panel collaboration-activity-panel"
    aria-labelledby="collaboration-activity-title"
  >
    <header class="dashboard-panel-head">
      <h2 id="collaboration-activity-title" class="card-title">对话活跃</h2>
      <p class="card-hint">消息密度与近 7 日有消息的任务数</p>
    </header>
    <div class="digital-workers-collab-inner-grid">
      <article class="dashboard-metric-tile dashboard-metric-tile--tone-primary dashboard-metric-tile--compact">
        <span class="dashboard-metric-tile__label">平均每事件消息数</span>
        <span class="dashboard-metric-tile__value">
          {{ formatHumanInLoopAverage(activity.averageMessagesPerEvent) }}
        </span>
        <span class="dashboard-metric-tile__hint">可见任务 {{ scopeEventCount }} 个</span>
      </article>
      <article class="dashboard-metric-tile dashboard-metric-tile--tone-success dashboard-metric-tile--compact">
        <span class="dashboard-metric-tile__label">活跃对话事件数</span>
        <span class="dashboard-metric-tile__value">{{ activity.activeConversationEventCount }}</span>
        <span class="dashboard-metric-tile__hint">近 7 个自然日内有消息</span>
      </article>
    </div>
  </section>
</template>
