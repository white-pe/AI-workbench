<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardDigitalWorkersCatalogStats } from '@/types/dashboard';

const props = defineProps<{
  catalog: DeDashboardDigitalWorkersCatalogStats;
}>();

const segments = computed(() => {
  const online = props.catalog.catalogStatus.online;
  const offline = props.catalog.catalogStatus.offline;
  const running = props.catalog.runtimeStatus.running;
  const total = Math.max(online + offline + running, 1);
  return [
    { key: 'online', label: '在线', count: online, share: (online / total) * 100 },
    { key: 'offline', label: '离线', count: offline, share: (offline / total) * 100 },
    { key: 'running', label: '运行中', count: running, share: (running / total) * 100 }
  ] as const;
});
</script>

<template>
  <div class="digital-workers-status-strip dash-card overview-panel" aria-label="状态分布">
    <header class="dashboard-panel-head">
      <h3 class="card-title">状态分布</h3>
      <p class="card-hint">运行中可与在线重叠</p>
    </header>
    <div
      class="digital-workers-status-strip__bar"
      role="img"
      :aria-label="`在线 ${catalog.catalogStatus.online}，离线 ${catalog.catalogStatus.offline}，运行中 ${catalog.runtimeStatus.running}`"
    >
      <div
        v-for="seg in segments"
        :key="seg.key"
        class="digital-workers-status-strip__segment"
        :class="`digital-workers-status-strip__segment--${seg.key}`"
        :style="{ flexGrow: seg.count, flexBasis: seg.count ? `${seg.share}%` : 0 }"
      />
    </div>
    <ul class="digital-workers-status-strip__legend">
      <li
        v-for="seg in segments"
        :key="seg.key"
        class="digital-workers-status-strip__item"
      >
        <span class="digital-workers-status-strip__dot" :class="`digital-workers-status-strip__dot--${seg.key}`" />
        {{ seg.label }}
        <strong>{{ seg.count }}</strong>
      </li>
    </ul>
  </div>
</template>
