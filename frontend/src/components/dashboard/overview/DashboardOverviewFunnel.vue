<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import type { ComposeOption } from 'echarts/core';
import type { FunnelSeriesOption } from 'echarts/charts';
import type { TooltipComponentOption } from 'echarts/components';
import VChart from 'vue-echarts';
import type { DeDashboardOverviewFunnelStep } from '@/types/dashboard';
import {
  OVERVIEW_LIFECYCLE_CHART_COLORS,
  OVERVIEW_LIFECYCLE_LABELS
} from '@/utils/dashboardOverview';
import { prefersReducedMotion } from '@/utils/echartsCore';

type FunnelChartOption = ComposeOption<FunnelSeriesOption | TooltipComponentOption>;

const props = defineProps<{
  steps: DeDashboardOverviewFunnelStep[];
  total: number;
}>();

const reduceMotion = ref(prefersReducedMotion());

const rows = computed(() => {
  const base = props.steps[0]?.count ?? props.total;
  return props.steps.map((step) => {
    const percent = base > 0 ? Math.round((step.count / base) * 100) : 0;
    return {
      ...step,
      label: OVERVIEW_LIFECYCLE_LABELS[step.stage] ?? step.stage,
      color: OVERVIEW_LIFECYCLE_CHART_COLORS[step.stage] ?? '#1f6fff',
      percent
    };
  });
});

const hasData = computed(() => rows.value.some((row) => row.count > 0));

const chartSummary = computed(() =>
  rows.value.map((row) => `${row.label} ${row.count}`).join('，')
);

const chartOption = computed<FunnelChartOption>(() => ({
  animation: !reduceMotion.value,
  tooltip: {
    trigger: 'item',
    backgroundColor: 'rgba(15, 23, 42, 0.92)',
    borderWidth: 0,
    padding: [8, 12],
    textStyle: {
      color: '#f8fafc',
      fontSize: 12
    },
    formatter: (params: unknown) => {
      const item = (Array.isArray(params) ? params[0] : params) as {
        name?: string;
        value?: number;
        data?: { percent?: number };
      };
      const name = item.name ?? '';
      const value = item.value ?? 0;
      const percent = item.data?.percent ?? 0;
      return `${name}<br/>${value} 个任务（${percent}% 相对首阶段）`;
    }
  },
  series: [
    {
      name: '生命周期漏斗',
      type: 'funnel',
      sort: 'none',
      gap: 6,
      left: '8%',
      width: '84%',
      top: 8,
      bottom: 8,
      minSize: '18%',
      maxSize: '100%',
      label: {
        show: true,
        position: 'inside',
        color: '#fff',
        fontSize: 11,
        fontWeight: 600,
        formatter: (params: unknown) => {
          const item = params as { name?: string; value?: number };
          return `${item.name ?? ''}\n${item.value ?? 0}`;
        }
      },
      labelLine: {
        show: false
      },
      itemStyle: {
        borderColor: '#fff',
        borderWidth: 2
      },
      emphasis: {
        label: {
          fontSize: 12
        }
      },
      data: rows.value.map((row) => ({
        name: row.label,
        value: row.count,
        percent: row.percent,
        itemStyle: { color: row.color }
      }))
    }
  ]
}));

let motionMedia: MediaQueryList | null = null;

function onMotionPreferenceChange() {
  reduceMotion.value = prefersReducedMotion();
}

onMounted(() => {
  motionMedia = window.matchMedia('(prefers-reduced-motion: reduce)');
  motionMedia.addEventListener('change', onMotionPreferenceChange);
});

onUnmounted(() => {
  motionMedia?.removeEventListener('change', onMotionPreferenceChange);
});
</script>

<template>
  <section class="funnel-card">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">生命周期漏斗</h2>
        <p class="card-hint">达到各阶段及以上的任务数</p>
      </div>
    </header>
    <p v-if="!hasData" class="funnel-empty">暂无漏斗数据</p>
    <div
      v-else
      class="funnel-chart-wrap"
      role="img"
      :aria-label="`生命周期漏斗图，${chartSummary}`"
    >
      <VChart class="funnel-chart" :option="chartOption" autoresize />
    </div>
  </section>
</template>

<style scoped lang="scss">
.funnel-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  box-sizing: border-box;
}

.card-hd-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.card-hd {
  flex-shrink: 0;
}

.funnel-empty {
  margin: 0;
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
}

.funnel-chart-wrap {
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
}

.funnel-chart {
  width: 100%;
  height: 100%;
  min-height: 280px;
}
</style>
