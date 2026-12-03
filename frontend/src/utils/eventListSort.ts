import type { DeEventSummary } from '@/types/workbench';

export function eventActivityKey(event: DeEventSummary): string {
  return event.updatedAt || event.createdAt;
}

export function compareEventsByRecent(a: DeEventSummary, b: DeEventSummary): number {
  return eventActivityKey(b).localeCompare(eventActivityKey(a));
}

export function sortEventsByRecent(list: DeEventSummary[]): DeEventSummary[] {
  return [...list].sort(compareEventsByRecent);
}

export function formatListTimeFromActivity(isoLike: string): string {
  const parsed = new Date(isoLike.replace(' ', 'T'));
  if (Number.isNaN(parsed.getTime())) return '刚刚';
  const now = new Date();
  const sameDay =
    parsed.getFullYear() === now.getFullYear() &&
    parsed.getMonth() === now.getMonth() &&
    parsed.getDate() === now.getDate();
  if (sameDay) {
    return parsed.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false });
  }
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  if (
    parsed.getFullYear() === yesterday.getFullYear() &&
    parsed.getMonth() === yesterday.getMonth() &&
    parsed.getDate() === yesterday.getDate()
  ) {
    return '昨天';
  }
  if (parsed.getFullYear() === now.getFullYear()) {
    const m = String(parsed.getMonth() + 1).padStart(2, '0');
    const d = String(parsed.getDate()).padStart(2, '0');
    return `${m}-${d}`;
  }
  const y = parsed.getFullYear();
  const m = String(parsed.getMonth() + 1).padStart(2, '0');
  const d = String(parsed.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function activityTimestamp(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  const h = String(now.getHours()).padStart(2, '0');
  const min = String(now.getMinutes()).padStart(2, '0');
  return `${y}-${m}-${d} ${h}:${min}`;
}
