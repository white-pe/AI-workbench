<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import type { ComposeOption } from 'echarts/core';
import type { LineSeriesOption } from 'echarts/charts';
import type {
  GridComponentOption,
  LegendComponentOption,
  TooltipComponentOption
} from 'echarts/components';
import VChart from 'vue-echarts';
import type { DeDashboardHumanInLoopBacklogTrend } from '@/types/dashboard';
import { DE_CHART_THEME, prefersReducedMotion } from '@/utils/echartsCore';

type ChartOption = ComposeOption<
  LineSeriesOption | GridComponentOption | TooltipComponentOption | LegendComponentOption
>;

const props = defineProps<{
  trend: DeDashboardHumanInLoopBacklogTrend;
}>();

const windowType = ref<'recent7Days' | 'recent30Days'>('recent7Days');
const reduceMotion = ref(prefersReducedMotion());

const points = computed(() =>
  windowType.value === 'recent7Days' ? props.trend.recent7Days : props.trend.recent30Days
);

const chartSummary = computed(() => {
  const created = points.value.reduce((sum, item) => sum + item.createdCount, 0);
  const open = points.value.at(-1)?.openEndOfDay ?? 0;
  return `新增合计 ${created}，最新日末未解决 ${open}`;
});

const chartOption = computed<ChartOption>(() => {
  const dates = points.value.map((p) => p.date);
  const isLong = windowType.value === 'recent30Days';

  return {
    animation: !reduceMotion.value,
    color: [DE_CHART_THEME.primary, DE_CHART_THEME.warning],
    grid: {
      left: 4,
      right: 8,
      top: 8,
      bottom: isLong ? 8 : 4,
      containLabel: true
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(15, 23, 42, 0.92)',
      borderWidth: 0,
      padding: [8, 12],
      textStyle: { color: '#f8fafc', fontSize: 12 }
    },
    legend: { show: false },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: dates,
      axisLine: { lineStyle: { color: DE_CHART_THEME.border } },
      axisTick: { show: false },
      axisLabel: {
        color: DE_CHART_THEME.textMuted,
        fontSize: 11,
        rotate: isLong ? 40 : 0,
        margin: isLong ? 10 : 8,
        formatter: (value: string) => (value.length >= 10 ? value.slice(5) : value)
      }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: DE_CHART_THEME.textMuted, fontSize: 11 },
      splitLine: {
        lineStyle: { color: DE_CHART_THEME.border, type: 'dashed' }
      }
    },
    series: [
      {
        name: '每日新增',
        type: 'line',
        smooth: 0.35,
        showSymbol: dates.length <= 14,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2 },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(31, 111, 255, 0.18)' },
              { offset: 1, color: 'rgba(31, 111, 255, 0.02)' }
            ]
          }
        },
        data: points.value.map((p) => p.createdCount)
      },
      {
        name: '日末未解决',
        type: 'line',
        smooth: 0.35,
        showSymbol: dates.length <= 14,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2 },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(245, 158, 11, 0.14)' },
              { offset: 1, color: 'rgba(245, 158, 11, 0.02)' }
            ]
          }
        },
        data: points.value.map((p) => p.openEndOfDay)
      }
    ]
  };
});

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
  <section class="dash-card overview-panel backlog-trend-panel trend-card">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">待办积压趋势</h2>
        <p class="card-hint">按日统计新增与日末未解决存量</p>
      </div>
      <el-segmented
        v-model="windowType"
        size="small"
        :options="[
          { label: '近7天', value: 'recent7Days' },
          { label: '近30天', value: 'recent30Days' }
        ]"
        aria-label="趋势时间范围"
      />
    </header>
    <div class="trend-legend" aria-hidden="true">
      <span class="trend-legend__item">
        <span class="trend-legend__dot trend-legend__dot--created" />
        每日新增
      </span>
      <span class="trend-legend__item">
        <span class="trend-legend__dot trend-legend__dot--open" />
        日末未解决
      </span>
    </div>
    <div
      class="trend-chart-wrap"
      role="img"
      :aria-label="`待办积压趋势折线图，${chartSummary}`"
    >
      <VChart class="trend-chart" :option="chartOption" autoresize />
    </div>
  </section>
</template>

<style scoped lang="scss">
.trend-card {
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

.trend-legend {
  display: flex;
  align-items: center;
  gap: var(--de-space-4);
  flex-shrink: 0;
  padding-bottom: var(--de-space-2);
  font-size: var(--de-font-xs);
  color: var(--de-text-muted);
}

.trend-legend__item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.trend-legend__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;

  &--created {
    background: var(--de-primary);
  }

  &--open {
    background: var(--de-warning);
  }
}

.trend-chart-wrap {
  flex: 1 1 auto;
  min-height: 220px;
  min-width: 0;
}

.trend-chart {
  width: 100%;
  height: 100%;
  min-height: 220px;
}
</style>
