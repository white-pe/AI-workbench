<script setup lang="ts">
defineProps<{
  averageResumeCount: number | null
  highResumeEventCount: number
}>()

function formatResumeAvg(value: number | null): string {
  if (value == null) return '—'
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}
</script>

<template>
  <section class="workflow-metric-panel" aria-labelledby="workflow-run-resume-title">
    <header class="dashboard-panel-head">
      <h2 id="workflow-run-resume-title" class="card-title">续跑统计</h2>
      <p class="card-hint workflow-resume-hint" title="高续跑指单事件续跑次数 ≥ 3">
        单事件续跑 ≥3 次
      </p>
    </header>

    <div class="workflow-metric-panel__stack">
      <article class="dashboard-metric-tile">
        <span class="dashboard-metric-tile__label">平均续跑次数</span>
        <span class="dashboard-metric-tile__value">{{ formatResumeAvg(averageResumeCount) }}</span>
      </article>
      <article class="dashboard-metric-tile">
        <span class="dashboard-metric-tile__label">高续跑事件数</span>
        <span
          class="dashboard-metric-tile__value"
          :class="{ 'dashboard-metric-tile__value--emphasis': highResumeEventCount > 0 }"
        >
          {{ highResumeEventCount }}
        </span>
      </article>
    </div>
  </section>
</template>

<style scoped lang="scss">
.workflow-metric-panel {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
  height: 100%;
}

.dashboard-panel-head {
  flex-shrink: 0;
}

.workflow-resume-hint {
  font-size: var(--de-font-xs);
  line-height: 1.35;
  white-space: nowrap;
}

.workflow-metric-panel__stack {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--de-space-3);
  min-height: 0;

  .dashboard-metric-tile {
    flex: 1;
    min-height: 72px;
  }
}
</style>
