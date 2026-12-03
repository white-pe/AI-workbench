<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import type { ComposeOption } from 'echarts/core';
import type { BarSeriesOption } from 'echarts/charts';
import type {
  GridComponentOption,
  LegendComponentOption,
  TooltipComponentOption
} from 'echarts/components';
import VChart from 'vue-echarts';
import type { DeDashboardOverviewBreakdownItem } from '@/types/dashboard';
import { mergePendingBreakdownSeries } from '@/utils/dashboardHumanInLoop';
import { DE_CHART_THEME, pendingStackBarGradient, prefersReducedMotion } from '@/utils/echartsCore';

type BarChartOption = ComposeOption<
  BarSeriesOption | GridComponentOption | LegendComponentOption | TooltipComponentOption
>;

const UNRESOLVED_SERIES = '未解决';
const RESOLVED_SERIES = '已解决';
const STACK_ID = 'pending';

const props = withDefaults(
  defineProps<{
    chartId: string;
    title: string;
    hint?: string;
    unresolvedItems: DeDashboardOverviewBreakdownItem[];
    allItems: DeDashboardOverviewBreakdownItem[];
    emptyText?: string;
    labeler: (id: string) => string;
  }>(),
  {
    emptyText: '暂无待办数据',
    hint: undefined
  }
);

const reduceMotion = ref(prefersReducedMotion());

const merged = computed(() =>
  mergePendingBreakdownSeries(props.unresolvedItems, props.allItems, props.labeler)
);

const hasData = computed(() => merged.value.totalCount > 0);

const chartHeight = computed(() => {
  const rows = Math.max(merged.value.rows.length, 1);
  return Math.max(200, Math.min(320, rows * 44 + 48));
});

function percentOf(count: number, total: number): number {
  if (!total) return 0;
  return Math.round((count / total) * 100);
}

const chartAriaLabel = computed(() => {
  if (!hasData.value) return `${props.title}，${props.emptyText}`;
  const parts = merged.value.rows.map(
    (row) =>
      `${row.label}：${UNRESOLVED_SERIES} ${row.unresolved} 条、${RESOLVED_SERIES} ${row.resolved} 条，合计 ${row.total} 条`
  );
  return `${props.title}。${parts.join('；')}`;
});

const chartOption = computed<BarChartOption>(() => {
  const { rows } = merged.value;
  const labels = rows.map((row) => row.label);

  return {
    animation: !reduceMotion.value,
    legend: { show: false },
    grid: {
      left: 8,
      right: 12,
      top: 4,
      bottom: 8,
      containLabel: true
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(15, 23, 42, 0.92)',
      borderWidth: 0,
      padding: [8, 12],
      textStyle: { color: '#f8fafc', fontSize: 12 },
      formatter: (params: unknown) => {
        const entries = Array.isArray(params) ? params : [params];
        if (!entries.length) return '';
        const name = String((entries[0] as { name?: string }).name ?? '');
        const row = rows.find((item) => item.label === name);
        const categoryTotal = row?.total ?? 0;
        const lines = entries.map((entry) => {
          const item = entry as { seriesName?: string; value?: number };
          const value = Number(item.value ?? 0);
          return `${item.seriesName ?? ''}：${value} 条（${percentOf(value, categoryTotal)}%）`;
        });
        return `${name}<br/>${lines.join('<br/>')}<br/>合计：${categoryTotal} 条`;
      }
    },
    xAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: DE_CHART_THEME.textMuted,
        fontSize: 11
      },
      splitLine: {
        lineStyle: { color: DE_CHART_THEME.border, type: 'dashed' }
      }
    },
    yAxis: {
      type: 'category',
      data: labels,
      inverse: true,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: DE_CHART_THEME.textMuted,
        fontSize: 12,
        width: 88,
        overflow: 'truncate'
      }
    },
    series: [
      {
        name: UNRESOLVED_SERIES,
        type: 'bar',
        stack: STACK_ID,
        data: rows.map((row) => row.unresolved),
        barMaxWidth: 20,
        itemStyle: { color: pendingStackBarGradient('unresolved') },
        emphasis: { focus: 'series' }
      },
      {
        name: RESOLVED_SERIES,
        type: 'bar',
        stack: STACK_ID,
        data: rows.map((row) => row.resolved),
        barMaxWidth: 20,
        itemStyle: {
          color: pendingStackBarGradient('resolved'),
          borderRadius: [0, 4, 4, 0]
        },
        emphasis: { focus: 'series' }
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
  <section
    class="dash-card overview-panel hitl-breakdown-chart"
    :aria-labelledby="`hitl-breakdown-${chartId}-title`"
  >
    <header class="card-hd">
      <div class="card-hd-text">
        <h2 :id="`hitl-breakdown-${chartId}-title`" class="card-title">{{ title }}</h2>
        <p v-if="hint" class="card-hint">{{ hint }}</p>
      </div>
    </header>

    <div v-if="hasData" class="hitl-breakdown-chart__legend trend-legend" aria-hidden="true">
      <span class="trend-legend__item">
        <span class="trend-legend__dot trend-legend__dot--unresolved" />
        {{ UNRESOLVED_SERIES }}
      </span>
      <span class="trend-legend__item">
        <span class="trend-legend__dot trend-legend__dot--resolved" />
        {{ RESOLVED_SERIES }}
      </span>
    </div>

    <div
      v-if="hasData"
      class="hitl-breakdown-chart__wrap"
      role="img"
      :aria-label="chartAriaLabel"
      :style="{ height: `${chartHeight}px` }"
    >
      <VChart class="hitl-breakdown-chart__canvas" :option="chartOption" autoresize />
    </div>
    <p v-else class="hitl-breakdown-chart__empty">{{ emptyText }}</p>
  </section>
</template>

<style scoped lang="scss">
.hitl-breakdown-chart {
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
  margin-bottom: var(--de-space-2);
}

.hitl-breakdown-chart__legend {
  flex-shrink: 0;
  padding-bottom: var(--de-space-2);
}

.trend-legend {
  display: flex;
  align-items: center;
  gap: var(--de-space-4);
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
  border-radius: 2px;

  &--unresolved {
    background: linear-gradient(
      90deg,
      color-mix(in srgb, var(--de-warning) 45%, transparent),
      var(--de-warning)
    );
  }

  &--resolved {
    background: linear-gradient(
      90deg,
      color-mix(in srgb, var(--de-success) 38%, transparent),
      var(--de-success)
    );
  }
}

.hitl-breakdown-chart__wrap {
  flex: 1;
  min-height: 200px;
  min-width: 0;
}

.hitl-breakdown-chart__canvas {
  width: 100%;
  height: 100%;
}

.hitl-breakdown-chart__empty {
  margin: 0;
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
  font-size: var(--de-font-sm);
  color: var(--de-text-muted);
  text-align: center;
}
</style>
