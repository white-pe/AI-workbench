<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardOverviewFolderStats } from '@/types/dashboard';
import { formatFolderRate } from '@/utils/dashboardOverview';

const props = defineProps<{
  stats: DeDashboardOverviewFolderStats;
}>();

const ratePercent = computed(() => Math.round(props.stats.rate * 100));

const ringStyle = computed(() => {
  const pct = Math.min(100, Math.max(0, ratePercent.value));
  return {
    background: `conic-gradient(
      var(--de-primary) 0 ${pct * 3.6}deg,
      var(--de-surface-2) ${pct * 3.6}deg 360deg
    )`
  };
});
</script>

<template>
  <section class="folder-card">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">文件夹收纳</h2>
        <p class="card-hint">当前用户侧栏中已归入文件夹的任务占比</p>
      </div>
    </header>
    <div class="folder-body">
      <div class="folder-rate" :aria-label="`收纳率 ${formatFolderRate(stats.rate)}`">
        <div class="folder-rate__ring" :style="ringStyle">
          <span class="folder-rate__value">{{ ratePercent }}%</span>
        </div>
      </div>
      <p class="folder-detail">
        <span class="folder-detail__count">{{ stats.folderedCount }}</span>
        <span class="folder-detail__sep">/</span>
        <span class="folder-detail__count">{{ stats.totalCount }}</span>
        <span class="folder-detail__suffix"> 个任务已收纳</span>
      </p>
    </div>
  </section>
</template>

<style scoped lang="scss">
.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.folder-card {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  box-sizing: border-box;
}

.card-hd {
  flex-shrink: 0;
}

.folder-body {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--de-space-5);
  flex-wrap: wrap;
  flex: 1 1 auto;
  min-height: 0;
}

.folder-rate__ring {
  display: grid;
  place-items: center;
  width: 88px;
  height: 88px;
  border-radius: 50%;
  position: relative;

  &::before {
    content: '';
    position: absolute;
    inset: 8px;
    border-radius: 50%;
    background: var(--de-surface-0);
    box-shadow: var(--de-shadow-inset);
  }
}

.folder-rate__value {
  position: relative;
  z-index: 1;
  font-family: var(--de-font-display);
  font-size: var(--de-font-lg);
  font-weight: 700;
  letter-spacing: -0.03em;
  color: var(--de-primary);
  font-variant-numeric: tabular-nums;
}

.folder-detail {
  margin: 0;
  font-size: var(--de-font-sm);
  line-height: var(--de-leading-relaxed);
  color: var(--de-text-secondary);
  font-variant-numeric: tabular-nums;
}

.folder-detail__count {
  font-weight: 600;
  color: var(--de-text);
}

.folder-detail__sep {
  margin: 0 2px;
  color: var(--de-text-muted);
}

.folder-detail__suffix {
  color: var(--de-text-muted);
}

@media (max-width: 480px) {
  .folder-body {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
