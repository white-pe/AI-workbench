import type { DeOverviewDisplayLifecycle } from '@/types/dashboard';
import { DE_CHART_THEME } from '@/utils/echartsCore';

export const OVERVIEW_LIFECYCLE_LABELS: Record<DeOverviewDisplayLifecycle, string> = {
  establishing: '规划中',
  awaiting_confirmation: '待执行',
  executing: '执行中',
  awaiting_acceptance: '待验收',
  completed: '已完成'
};

export const OVERVIEW_LIFECYCLE_TONES: Record<DeOverviewDisplayLifecycle, string> = {
  establishing: 'var(--de-info)',
  awaiting_confirmation: 'var(--de-warning)',
  executing: 'var(--de-primary)',
  awaiting_acceptance: 'var(--de-success)',
  completed: 'var(--de-success)'
};

/** ECharts segment colors (aligned with OVERVIEW_LIFECYCLE_TONES). */
export const OVERVIEW_LIFECYCLE_CHART_COLORS: Record<DeOverviewDisplayLifecycle, string> = {
  establishing: DE_CHART_THEME.info,
  awaiting_confirmation: DE_CHART_THEME.warning,
  executing: DE_CHART_THEME.primary,
  awaiting_acceptance: DE_CHART_THEME.success,
  completed: DE_CHART_THEME.success
};

export function formatOverviewDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—';
  if (seconds < 60) return `${seconds} 秒`;
  if (seconds < 3600) {
    const minutes = Math.round(seconds / 60);
    return `${minutes} 分钟`;
  }
  const hours = seconds / 3600;
  if (hours < 24) return `${hours.toFixed(1)} 小时`;
  const days = hours / 24;
  return `${days.toFixed(1)} 天`;
}

export function formatFolderRate(rate: number): string {
  return `${Math.round(rate * 100)}%`;
}
