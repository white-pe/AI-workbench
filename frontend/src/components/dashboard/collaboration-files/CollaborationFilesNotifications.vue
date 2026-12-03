<script setup lang="ts">
import { computed } from 'vue';
import type {
  DeDashboardCollaborationFilesNotificationStats,
  DeDashboardOverviewBreakdownItem
} from '@/types/dashboard';
import { formatCollaborationFilesRate } from '@/utils/dashboardCollaborationFiles';
import DashboardOverviewBreakdownList from '@/components/dashboard/overview/DashboardOverviewBreakdownList.vue';

const props = defineProps<{
  stats: DeDashboardCollaborationFilesNotificationStats;
  kindBreakdown: DeDashboardOverviewBreakdownItem[];
  emailStatusBreakdown: DeDashboardOverviewBreakdownItem[];
}>();

const kpis = computed(() => [
  { key: 'total', label: '通知总数', value: props.stats.totalCount, tone: 'primary' as const },
  { key: 'unread', label: '未读通知', value: props.stats.unreadCount, tone: 'warning' as const },
  {
    key: 'readRate',
    label: '已读率',
    value: formatCollaborationFilesRate(props.stats.readRate),
    hint: '当前用户 · 可见任务范围',
    tone: 'success' as const
  }
]);
</script>

<template>
  <section class="dash-card overview-panel collaboration-notifications-panel" aria-label="通知统计">
    <header class="dashboard-panel-head">
      <h2 class="card-title">通知概览</h2>
      <p class="card-hint">我的站内通知 · 统计范围内事件</p>
    </header>
    <div class="dashboard-kpi-grid dashboard-kpi-grid--3 collaboration-notifications-kpis">
      <article
        v-for="card in kpis"
        :key="card.key"
        class="dashboard-kpi-card"
        :class="`dashboard-kpi-card--${card.tone}`"
      >
        <span class="dashboard-kpi-card__accent" aria-hidden="true" />
        <p class="dashboard-kpi-card__label">{{ card.label }}</p>
        <p class="dashboard-kpi-card__value">{{ card.value }}</p>
        <p v-if="card.hint" class="dashboard-kpi-card__hint">{{ card.hint }}</p>
      </article>
    </div>
    <div class="dashboard-breakdown-grid collaboration-notifications-breakdown">
      <DashboardOverviewBreakdownList
        class="dash-card overview-panel"
        title="通知类型"
        hint="站内通知 kind"
        :items="kindBreakdown"
        empty-text="暂无通知"
      />
      <DashboardOverviewBreakdownList
        class="dash-card overview-panel"
        title="邮件发送状态"
        hint="关联通知的 SMTP 结果"
        :items="emailStatusBreakdown"
        empty-text="暂无通知"
      />
    </div>
  </section>
</template>

<style scoped lang="scss">
.collaboration-notifications-panel {
  display: flex;
  flex-direction: column;
  gap: var(--de-space-4);
  min-width: 0;
}
</style>
