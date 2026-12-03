import type { DeWorkflowRunStatus } from '@/types/dashboard';
import { formatOverviewDuration } from '@/utils/dashboardOverview';

export const WORKFLOW_RUN_STATUS_LABELS: Record<DeWorkflowRunStatus, string> = {
  pending: '待启动',
  running: '运行中',
  paused: '已暂停',
  completed: '已完成',
  failed: '失败',
  cancelled: '已取消'
};

export const WORKFLOW_RUN_STATUS_TONES: Record<DeWorkflowRunStatus, string> = {
  pending: 'var(--de-text-muted)',
  running: 'var(--de-primary)',
  paused: 'var(--de-warning)',
  completed: 'var(--de-success)',
  failed: 'var(--de-danger)',
  cancelled: 'var(--de-text-muted)'
};

export const WORKFLOW_TIME_WINDOW_LABELS: Record<string, string> = {
  today: '今日',
  thisWeek: '本周',
  thisMonth: '本月',
  recent7Days: '近 7 天',
  recent30Days: '近 30 天'
};

export function formatWorkflowRate(rate: number | null | undefined): string {
  if (rate == null) return '—';
  return `${Math.round(rate * 1000) / 10}%`;
}

export { formatOverviewDuration as formatWorkflowDuration };
