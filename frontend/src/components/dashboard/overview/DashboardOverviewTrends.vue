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
import type { DeDashboardOverviewTrendPoint, DeDashboardOverviewTrends } from '@/types/dashboard';
import { DE_CHART_THEME, prefersReducedMotion } from '@/utils/echartsCore';

type TrendChartOption = ComposeOption<
  LineSeriesOption | GridComponentOption | TooltipComponentOption | LegendComponentOption
>;

const props = defineProps<{
  trends: DeDashboardOverviewTrends;
}>();

const windowType = ref<'recent7Days' | 'recent30Days'>('recent7Days');
const reduceMotion = ref(prefersReducedMotion());

const points = computed<DeDashboardOverviewTrendPoint[]>(() =>
  windowType.value === 'recent7Days' ? props.trends.recent7Days : props.trends.recent30Days
);

const chartSummary = computed(() => {
  const created = points.value.reduce((sum, item) => sum + item.dailyCreated, 0);
  const completed = points.value.reduce((sum, item) => sum + item.dailyCompleted, 0);
  return `创建合计 ${created}，完成合计 ${completed}`;
});

const chartOption = computed<TrendChartOption>(() => {
  const dates = points.value.map((item) => item.date);
  const isLongRange = windowType.value === 'recent30Days';

  return {
    animation: !reduceMotion.value,
    color: [DE_CHART_THEME.primary, DE_CHART_THEME.success],
    grid: {
      left: 4,
      right: 8,
      top: 8,
      bottom: isLongRange ? 8 : 4,
      containLabel: true
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(15, 23, 42, 0.92)',
      borderWidth: 0,
      padding: [8, 12],
      textStyle: {
        color: '#f8fafc',
        fontSize: 12
      },
      axisPointer: {
        type: 'line',
        lineStyle: {
          color: DE_CHART_THEME.border,
          type: 'dashed'
        }
      }
    },
    legend: {
      show: false
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: dates,
      axisLine: {
        lineStyle: { color: DE_CHART_THEME.border }
      },
      axisTick: { show: false },
      axisLabel: {
        color: DE_CHART_THEME.textMuted,
        fontSize: 11,
        rotate: isLongRange ? 40 : 0,
        margin: isLongRange ? 10 : 8,
        formatter: (value: string) => (value.length >= 10 ? value.slice(5) : value)
      }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: DE_CHART_THEME.textMuted,
        fontSize: 11
      },
      splitLine: {
        lineStyle: {
          color: DE_CHART_THEME.border,
          type: 'dashed'
        }
      }
    },
    series: [
      {
        name: '创建',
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
        data: points.value.map((item) => item.dailyCreated)
      },
      {
        name: '完成',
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
              { offset: 0, color: 'rgba(16, 185, 129, 0.16)' },
              { offset: 1, color: 'rgba(16, 185, 129, 0.02)' }
            ]
          }
        },
        data: points.value.map((item) => item.dailyCompleted)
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
  <section class="trend-card">
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 class="card-title">创建/完成趋势</h2>
        <p class="card-hint">按日统计</p>
      </div>
      <el-segmented
        v-model="windowType"
        size="small"
        :options="[
          { label: '近7天', value: 'recent7Days' },
          { label: '近30天', value: 'recent30Days' }
        ]"
      />
    </header>
    <div class="trend-legend" aria-hidden="true">
      <span class="trend-legend__item">
        <span class="trend-legend__dot trend-legend__dot--created" />
        创建
      </span>
      <span class="trend-legend__item">
        <span class="trend-legend__dot trend-legend__dot--completed" />
        完成
      </span>
    </div>
    <div
      class="trend-chart-wrap"
      role="img"
      :aria-label="`创建与完成趋势折线图，${chartSummary}`"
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

  &--completed {
    background: var(--de-success);
  }
}

.trend-chart-wrap {
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
}

.trend-chart {
  width: 100%;
  height: 100%;
  min-height: 140px;
}
</style>
