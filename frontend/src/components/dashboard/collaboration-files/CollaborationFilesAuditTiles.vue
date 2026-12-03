<script setup lang="ts">
import type { DeDashboardCollaborationFilesCollaborationAudit } from '@/types/dashboard';

defineProps<{
  audit: DeDashboardCollaborationFilesCollaborationAudit;
}>();
</script>

<template>
  <section
    class="dash-card overview-panel collaboration-audit-panel"
    aria-labelledby="collaboration-audit-title"
  >
    <header class="dashboard-panel-head">
      <h2 id="collaboration-audit-title" class="card-title">协作审计</h2>
      <p class="card-hint">事件重命名与 Manager 澄清请求留痕</p>
    </header>
    <div class="digital-workers-collab-inner-grid">
      <article class="dashboard-metric-tile dashboard-metric-tile--tone-primary dashboard-metric-tile--compact">
        <span class="dashboard-metric-tile__label">事件重命名</span>
        <span class="dashboard-metric-tile__value">{{ audit.eventRenameCount }}</span>
        <span class="dashboard-metric-tile__hint">工作台修改事件标题</span>
      </article>
      <article class="dashboard-metric-tile dashboard-metric-tile--tone-warning dashboard-metric-tile--compact">
        <span class="dashboard-metric-tile__label">Manager 澄清请求</span>
        <span class="dashboard-metric-tile__value">{{ audit.managerClarificationCount }}</span>
        <span class="dashboard-metric-tile__hint">任务过简未产出流程</span>
      </article>
    </div>
  </section>
</template>
