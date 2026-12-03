import type { DeDashboardOverviewBreakdownItem } from '@/types/dashboard';
import { DE_CHART_THEME } from '@/utils/echartsCore';

const STATUS_LABELS: Record<string, string> = {
  OK: 'OK',
  NEED_HUMAN: '需人工',
  BLOCKED: '阻塞',
  FAILED: '失败',
  other: '其他'
};

const SOURCE_LABELS: Record<string, string> = {
  agent_result: 'Agent 结果',
  requires_human_review: '人工审核',
  protocol_parse_failed: '协议解析失败'
};

export function formatHumanInLoopRate(rate: number | null | undefined): string {
  if (rate == null) return '—';
  return `${(rate * 100).toFixed(1)}%`;
}

export function formatHumanInLoopDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—';
  if (seconds < 60) return `${seconds} 秒`;
  if (seconds < 3600) return `${Math.round(seconds / 60)} 分钟`;
  if (seconds < 86400) return `${(seconds / 3600).toFixed(1)} 小时`;
  return `${(seconds / 86400).toFixed(1)} 天`;
}

export function formatHumanInLoopAverage(value: number | null | undefined): string {
  if (value == null) return '—';
  return value.toFixed(2);
}

export function labelPendingStatus(id: string): string {
  return STATUS_LABELS[id] ?? id;
}

export function labelPendingSource(id: string): string {
  return SOURCE_LABELS[id] ?? id;
}

export function labelPendingActionType(id: string): string {
  if (id === 'confirm') return '确认';
  if (id === 'review') return '审核';
  if (id === 'retry') return '重试';
  return id;
}

export function breakdownWithLabels(
  items: DeDashboardOverviewBreakdownItem[],
  labeler: (id: string) => string
): DeDashboardOverviewBreakdownItem[] {
  return items.map((item) => ({
    ...item,
    label: labeler(item.id)
  }));
}

export type HumanInLoopBreakdownChartKind = 'status' | 'actionType' | 'source';

const STATUS_CHART_COLORS: Record<string, string> = {
  OK: DE_CHART_THEME.success,
  NEED_HUMAN: DE_CHART_THEME.warning,
  BLOCKED: '#f59e0b',
  FAILED: '#ef4444',
  other: DE_CHART_THEME.textMuted
};

const ACTION_TYPE_CHART_COLORS: Record<string, string> = {
  confirm: DE_CHART_THEME.primary,
  review: DE_CHART_THEME.info,
  retry: DE_CHART_THEME.warning
};

const SOURCE_CHART_COLORS: Record<string, string> = {
  agent_result: DE_CHART_THEME.primary,
  requires_human_review: DE_CHART_THEME.info,
  protocol_parse_failed: DE_CHART_THEME.warning
};

const FALLBACK_CHART_COLORS = [
  DE_CHART_THEME.primary,
  DE_CHART_THEME.info,
  DE_CHART_THEME.success,
  DE_CHART_THEME.warning,
  '#8b5cf6',
  DE_CHART_THEME.textMuted
];

export function colorForPendingBreakdownItem(
  item: DeDashboardOverviewBreakdownItem,
  kind: HumanInLoopBreakdownChartKind
): string {
  if (kind === 'status') {
    return STATUS_CHART_COLORS[item.id] ?? FALLBACK_CHART_COLORS[0];
  }
  if (kind === 'actionType') {
    return ACTION_TYPE_CHART_COLORS[item.id] ?? FALLBACK_CHART_COLORS[1];
  }
  return SOURCE_CHART_COLORS[item.id] ?? FALLBACK_CHART_COLORS[2];
}

export function sortBreakdownByCount(
  items: DeDashboardOverviewBreakdownItem[]
): DeDashboardOverviewBreakdownItem[] {
  return [...items].sort((a, b) => b.count - a.count || a.label.localeCompare(b.label, 'zh'));
}

export interface MergedPendingBreakdownRow {
  id: string;
  label: string;
  unresolved: number;
  resolved: number;
  total: number;
}

/** 由未解决 + 全量分布推导各维度堆叠条（已解决 = 全量 − 未解决）。 */
export function mergePendingBreakdownSeries(
  unresolved: DeDashboardOverviewBreakdownItem[],
  all: DeDashboardOverviewBreakdownItem[],
  labeler: (id: string) => string
): {
  rows: MergedPendingBreakdownRow[];
  unresolvedTotal: number;
  resolvedTotal: number;
  totalCount: number;
} {
  const unresolvedMap = new Map(unresolved.map((item) => [item.id, item.count]));
  const allMap = new Map(all.map((item) => [item.id, item.count]));
  const ids = new Set([...unresolvedMap.keys(), ...allMap.keys()]);

  const rows = [...ids]
    .map((id) => {
      const unresolvedCount = unresolvedMap.get(id) ?? 0;
      const total = allMap.get(id) ?? 0;
      const resolvedCount = Math.max(0, total - unresolvedCount);
      return {
        id,
        label: labeler(id),
        unresolved: unresolvedCount,
        resolved: resolvedCount,
        total
      };
    })
    .sort((a, b) => b.total - a.total || a.label.localeCompare(b.label, 'zh'));

  const unresolvedTotal = unresolved.reduce((sum, item) => sum + item.count, 0);
  const allTotal = all.reduce((sum, item) => sum + item.count, 0);
  const resolvedTotal = Math.max(0, allTotal - unresolvedTotal);

  return { rows, unresolvedTotal, resolvedTotal, totalCount: allTotal };
}

export const HUMAN_IN_LOOP_TIME_WINDOW_ORDER: { key: string; label: string }[] = [
  { key: 'today', label: '今日' },
  { key: 'thisWeek', label: '本周' },
  { key: 'thisMonth', label: '本月' },
  { key: 'recent7Days', label: '近7天' },
  { key: 'recent30Days', label: '近30天' }
];
