import type { DeEventSummary } from '@/types/workbench';

const LIFECYCLE_LABELS: Record<string, string> = {
  draft: '草稿',
  establishing: '建立任务中',
  awaiting_confirmation: '待确认规划',
  executing: '执行中',
  awaiting_acceptance: '待验收',
  completed: '已完成'
};

export function eventLifecycleLabel(lifecycle?: string): string {
  if (!lifecycle) return '';
  return LIFECYCLE_LABELS[lifecycle] ?? lifecycle;
}

export function isPreExecutionLifecycle(lifecycle?: string): boolean {
  return (
    lifecycle === 'draft' ||
    lifecycle === 'establishing' ||
    lifecycle === 'awaiting_confirmation'
  );
}

export function isEventCompleted(event: Pick<DeEventSummary, 'lifecycle' | 'status'>): boolean {
  if (event.lifecycle) return event.lifecycle === 'completed';
  return event.status === 'completed';
}

export function isEventInProgress(event: Pick<DeEventSummary, 'lifecycle' | 'status'>): boolean {
  return !isEventCompleted(event);
}

export function isAwaitingAcceptance(lifecycle?: string): boolean {
  return lifecycle === 'awaiting_acceptance';
}

export function canAcceptLifecycle(lifecycle?: string): boolean {
  return isAwaitingAcceptance(lifecycle);
}

export function summaryLifecycleLabel(event: DeEventSummary): string {
  return event.statusLabel ?? eventLifecycleLabel(event.lifecycle);
}
