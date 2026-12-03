import { use } from 'echarts/core';
import { BarChart, FunnelChart, LineChart } from 'echarts/charts';
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

use([
  CanvasRenderer,
  LineChart,
  BarChart,
  FunnelChart,
  GridComponent,
  TooltipComponent,
  LegendComponent
]);

/** Chart colors aligned with `styles/variables.scss` tokens. */
export const DE_CHART_THEME = {
  primary: '#1f6fff',
  info: '#2563eb',
  success: '#10b981',
  warning: '#d97706',
  text: '#0f172a',
  textMuted: '#94a3b8',
  border: '#e4e7ee',
  surface: '#f1f4f9'
} as const;

/** 待办堆叠条：与 KPI `warning` / `success` 及积压趋势图例一致。 */
export const DE_CHART_PENDING_STACK = {
  unresolved: DE_CHART_THEME.warning,
  resolved: DE_CHART_THEME.success
} as const;

export function pendingStackBarGradient(kind: 'unresolved' | 'resolved') {
  const base =
    kind === 'unresolved' ? DE_CHART_PENDING_STACK.unresolved : DE_CHART_PENDING_STACK.resolved;
  const soft =
    kind === 'unresolved' ? 'rgba(217, 119, 6, 0.45)' : 'rgba(16, 185, 129, 0.38)';
  return {
    type: 'linear' as const,
    x: 0,
    y: 0,
    x2: 1,
    y2: 0,
    colorStops: [
      { offset: 0, color: soft },
      { offset: 1, color: base }
    ]
  };
}

export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined') {
    return false;
  }
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
