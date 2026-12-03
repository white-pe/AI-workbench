export function formatRiskComplianceRate(value: number | null | undefined): string {
  if (value == null) return '—';
  return `${(value * 100).toFixed(1)}%`;
}

export function formatRiskComplianceAverage(value: number | null | undefined): string {
  if (value == null) return '—';
  return String(value);
}

const LIFECYCLE_LABELS: Record<string, string> = {
  establishing: '规划中',
  awaiting_confirmation: '待执行',
  executing: '执行中',
  awaiting_acceptance: '待验收',
  completed: '已完成'
};

export function labelRiskLifecycle(id: string): string {
  return LIFECYCLE_LABELS[id] ?? id;
}
