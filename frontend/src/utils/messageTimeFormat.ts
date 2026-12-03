export const TIME_SEPARATOR_THRESHOLD_MINUTES = 5;

export function parseMessageAtMinutes(at: string): number | null {
  const trimmed = at.trim();
  const full = trimmed.match(/^(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2})$/);
  if (full) {
    const hours = Number(full[4]);
    const minutes = Number(full[5]);
    if (hours > 23 || minutes > 59) return null;
    return hours * 60 + minutes;
  }
  const hm = trimmed.match(/^(\d{1,2}):(\d{2})$/);
  if (!hm) return null;
  const hours = Number(hm[1]);
  const minutes = Number(hm[2]);
  if (hours > 23 || minutes > 59) return null;
  return hours * 60 + minutes;
}

function formatDatePrefix(date: Date): string {
  return `${date.getFullYear()}年${date.getMonth() + 1}月${date.getDate()}日`;
}

export function formatMessageTimeLabel(at: string, eventCreatedAt?: string): string {
  const trimmed = at.trim();
  if (/^\d{1,2}:\d{2}$/.test(trimmed)) {
    const base = eventCreatedAt
      ? new Date(eventCreatedAt.replace(' ', 'T'))
      : new Date();
    if (!Number.isNaN(base.getTime())) {
      return `${formatDatePrefix(base)} ${trimmed}`;
    }
    return trimmed;
  }
  const parsed = new Date(trimmed.replace(' ', 'T'));
  if (Number.isNaN(parsed.getTime())) return trimmed;
  const time = parsed.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false
  });
  return `${formatDatePrefix(parsed)} ${time}`;
}
