<script setup lang="ts">
import type { DeDashboardCollaborationFilesSnapshot } from '@/types/dashboard';
import CollaborationFilesMessageKpis from '@/components/dashboard/collaboration-files/CollaborationFilesMessageKpis.vue';
import CollaborationFilesMessageKindChart from '@/components/dashboard/collaboration-files/CollaborationFilesMessageKindChart.vue';
import CollaborationFilesMessageTrend from '@/components/dashboard/collaboration-files/CollaborationFilesMessageTrend.vue';
import CollaborationFilesMessageActivity from '@/components/dashboard/collaboration-files/CollaborationFilesMessageActivity.vue';
import CollaborationFilesFileKpis from '@/components/dashboard/collaboration-files/CollaborationFilesFileKpis.vue';
import CollaborationFilesFileBreakdown from '@/components/dashboard/collaboration-files/CollaborationFilesFileBreakdown.vue';
import CollaborationFilesNotifications from '@/components/dashboard/collaboration-files/CollaborationFilesNotifications.vue';
import CollaborationFilesAuditTiles from '@/components/dashboard/collaboration-files/CollaborationFilesAuditTiles.vue';

defineProps<{
  snapshot: DeDashboardCollaborationFilesSnapshot;
}>();
</script>

<template>
  <div class="collaboration-files-body">
    <section class="overview-section">
      <h2 class="overview-section__title">消息概览</h2>
      <CollaborationFilesMessageKpis
        :totals="snapshot.messageTotals"
        :scope-event-count="snapshot.scopeEventCount"
      />
      <CollaborationFilesMessageKindChart :items="snapshot.messageKindBreakdown" />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">消息趋势与活跃</h2>
      <div class="collaboration-efficiency-grid">
        <CollaborationFilesMessageActivity
          :activity="snapshot.messageActivity"
          :scope-event-count="snapshot.scopeEventCount"
        />
        <CollaborationFilesMessageTrend :trend="snapshot.messageTrend" />
      </div>
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">文件资产</h2>
      <CollaborationFilesFileKpis :totals="snapshot.fileTotals" />
      <CollaborationFilesFileBreakdown
        :ext-breakdown="snapshot.fileExtBreakdown"
        :source-breakdown="snapshot.fileSourceBreakdown"
      />
    </section>

    <section class="overview-section">
      <h2 class="overview-section__title">通知与协作审计</h2>
      <div class="collaboration-footer-duo">
        <CollaborationFilesNotifications
          :stats="snapshot.notificationStats"
          :kind-breakdown="snapshot.notificationKindBreakdown"
          :email-status-breakdown="snapshot.notificationEmailStatusBreakdown"
        />
        <CollaborationFilesAuditTiles :audit="snapshot.collaborationAudit" />
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.collaboration-footer-duo {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(280px, 0.55fr);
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
</style>
