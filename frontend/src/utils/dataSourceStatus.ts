export type DataSourceStatusTone = 'done' | 'info' | 'neutral' | 'failed';

export function dataSourceStatusTone(status: string): DataSourceStatusTone {
  const normalized = status.trim().toLowerCase();
  if (normalized === 'active') return 'done';
  if (normalized === 'inactive' || normalized === 'disabled') return 'neutral';
  if (normalized === 'error' || normalized === 'failed') return 'failed';
  return 'info';
}

export function dataSourceStatusLabel(status: string): string {
  const normalized = status.trim().toLowerCase();
  if (normalized === 'active') return '可用';
  if (normalized === 'inactive' || normalized === 'disabled') return '停用';
  if (normalized === 'error' || normalized === 'failed') return '异常';
  return status;
}
