<script setup lang="ts">
import { computed } from 'vue';
import type {
  DeDashboardHumanInLoopGuidanceStats,
  DeDashboardHumanInLoopHumanConfirmationStats
} from '@/types/dashboard';
import { HUMAN_IN_LOOP_TIME_WINDOW_ORDER } from '@/utils/dashboardHumanInLoop';

const props = defineProps<{
  userGuidance: DeDashboardHumanInLoopGuidanceStats;
  humanConfirmation: DeDashboardHumanInLoopHumanConfirmationStats;
}>();

const guidanceKpis = computed(() => [
  { label: '引导排队', value: props.userGuidance.totals.queued },
  { label: '引导送达', value: props.userGuidance.totals.delivered },
  { label: '带引导恢复', value: props.userGuidance.totals.resumedWithGuidance }
]);

const emailKpis = computed(() => [
  { label: '邮件已发送', value: props.humanConfirmation.totals.emailsSent, tone: 'primary' as const },
  { label: '邮件跳过', value: props.humanConfirmation.totals.emailsSkipped, tone: undefined },
  {
    label: '发送失败',
    value: props.humanConfirmation.totals.emailsFailed,
    tone: 'danger' as const
  }
]);

const guidanceMetricColumns = [
  { key: 'queued', label: '排队' },
  { key: 'delivered', label: '送达' },
  { key: 'resumedWithGuidance', label: '恢复' }
] as const;

const emailMetricColumns = [
  { key: 'emailsSent' as const, label: '发送' },
  { key: 'emailsSkipped' as const, label: '跳过' },
  { key: 'emailsFailed' as const, label: '失败' }
];

const guidanceWindows = computed(() =>
  HUMAN_IN_LOOP_TIME_WINDOW_ORDER.filter((w) => props.userGuidance.timeWindow[w.key]).map((w) => ({
    key: w.key,
    label: w.label,
    counts: props.userGuidance.timeWindow[w.key]
  }))
);

const emailWindows = computed(() =>
  HUMAN_IN_LOOP_TIME_WINDOW_ORDER.filter((w) => props.humanConfirmation.timeWindow[w.key]).map(
    (w) => ({
      key: w.key,
      label: w.label,
      counts: props.humanConfirmation.timeWindow[w.key]
    })
  )
);
</script>

<template>
  <div class="hitl-guidance-duo">
    <section
      class="dash-card overview-panel hitl-guidance-panel"
      aria-labelledby="hitl-guidance-audit-title"
    >
      <header class="card-hd">
        <div class="card-hd-text">
          <h2 id="hitl-guidance-audit-title" class="card-title">用户引导</h2>
          <p class="card-hint">执行中用户补充说明的排队、送达与恢复审计</p>
        </div>
      </header>

      <div class="hitl-audit-totals digital-workers-context digital-workers-collab-summary">
        <article
          v-for="kpi in guidanceKpis"
          :key="kpi.label"
          class="dashboard-metric-tile dashboard-metric-tile--compact"
        >
          <span class="dashboard-metric-tile__label">{{ kpi.label }}</span>
          <span class="dashboard-metric-tile__value">{{ kpi.value }}</span>
        </article>
      </div>

      <div class="hitl-audit-windows">
        <h3 class="hitl-audit-windows__title">按时间窗口</h3>
        <div class="hitl-window-table-wrap">
          <table class="hitl-window-table" aria-label="用户引导时间窗口">
            <thead>
              <tr>
                <th scope="col">时段</th>
                <th v-for="col in guidanceMetricColumns" :key="col.key" scope="col">
                  {{ col.label }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in guidanceWindows" :key="row.key">
                <th scope="row">{{ row.label }}</th>
                <td v-for="col in guidanceMetricColumns" :key="col.key">
                  {{ row.counts[col.key] }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section
      class="dash-card overview-panel hitl-guidance-panel"
      aria-labelledby="hitl-email-audit-title"
    >
      <header class="card-hd">
        <div class="card-hd-text">
          <h2 id="hitl-email-audit-title" class="card-title">人工确认邮件</h2>
          <p class="card-hint">工作流验收相关 SMTP 发送、跳过与失败审计</p>
        </div>
      </header>

      <div class="hitl-audit-totals digital-workers-context digital-workers-collab-summary">
        <article
          v-for="kpi in emailKpis"
          :key="kpi.label"
          class="dashboard-metric-tile dashboard-metric-tile--compact"
          :class="{
            'dashboard-metric-tile--tone-primary': kpi.tone === 'primary',
            'dashboard-metric-tile--tone-danger': kpi.tone === 'danger'
          }"
        >
          <span class="dashboard-metric-tile__label">{{ kpi.label }}</span>
          <span class="dashboard-metric-tile__value">{{ kpi.value }}</span>
        </article>
      </div>

      <div class="hitl-audit-windows">
        <h3 class="hitl-audit-windows__title">按时间窗口</h3>
        <div class="hitl-window-table-wrap">
          <table class="hitl-window-table" aria-label="人工确认邮件时间窗口">
            <thead>
              <tr>
                <th scope="col">时段</th>
                <th v-for="col in emailMetricColumns" :key="col.key" scope="col">
                  {{ col.label }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in emailWindows" :key="row.key">
                <th scope="row">{{ row.label }}</th>
                <td
                  v-for="col in emailMetricColumns"
                  :key="col.key"
                  :class="{ 'is-danger': col.key === 'emailsFailed' && row.counts[col.key] > 0 }"
                >
                  {{ row.counts[col.key] }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/dashboard-overview' as overview;

.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.card-hd {
  flex-shrink: 0;
  margin-bottom: var(--de-space-3);
}

.hitl-audit-totals {
  margin-bottom: 0;
}

.hitl-audit-windows {
  margin-top: var(--de-space-4);
  padding-top: var(--de-space-4);
  border-top: 1px solid var(--de-border);
  min-width: 0;
}

.hitl-audit-windows__title {
  margin: 0 0 var(--de-space-3);
  font-size: var(--de-font-xs);
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--de-text-muted);
}

.hitl-window-table-wrap {
  @include overview.overview-inner-tile;
  padding: 0;
  overflow-x: auto;
}

.hitl-window-table {
  width: 100%;
  min-width: 280px;
  border-collapse: collapse;
  font-size: var(--de-font-sm);

  th,
  td {
    padding: var(--de-space-2) var(--de-space-3);
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  thead th {
    font-size: var(--de-font-xs);
    font-weight: 600;
    color: var(--de-text-muted);
    background: var(--de-surface-1);
    border-bottom: 1px solid var(--de-border);
  }

  tbody th[scope='row'] {
    text-align: left;
    font-weight: 600;
    color: var(--de-text-secondary);
    background: var(--de-surface-0);
  }

  tbody td {
    font-family: var(--de-font-display);
    font-weight: 700;
    color: var(--de-text);
  }

  tbody tr + tr th,
  tbody tr + tr td {
    border-top: 1px solid color-mix(in srgb, var(--de-border) 70%, transparent);
  }

  tbody tr:hover td,
  tbody tr:hover th[scope='row'] {
    background: color-mix(in srgb, var(--de-primary) 4%, var(--de-surface-0));
  }

  td.is-danger {
    color: var(--de-danger);
  }
}
</style>
