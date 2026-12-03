const STORAGE_KEY = 'linli.userId';

export function getStoredUserIdString(): string | null {
  if (typeof localStorage === 'undefined') return null;
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!/^\d+$/.test(trimmed) || trimmed === '0') return null;
  return trimmed;
}

function parseUserIdForNumber(raw: unknown): number | null {
  const stored = typeof raw === 'string' ? raw.trim() : raw;
  if (typeof stored !== 'string' || !/^\d+$/.test(stored)) return null;
  const parsed = Number(stored);
  if (!Number.isSafeInteger(parsed) || parsed <= 0) return null;
  return parsed;
}

/** 仅适用于小整数 userId；雪花 id 请用 getStoredUserIdString。 */
export function getCurrentUserId(): number | null {
  return parseUserIdForNumber(
    typeof localStorage === 'undefined' ? null : localStorage.getItem(STORAGE_KEY)
  );
}

export function setCurrentUserId(userId: string | number) {
  if (typeof localStorage === 'undefined') return;
  const raw = typeof userId === 'string' ? userId.trim() : String(userId);
  if (!/^\d+$/.test(raw) || raw === '0') return;
  localStorage.setItem(STORAGE_KEY, raw);
}

export function getCurrentUserKey(): string {
  return getStoredUserIdString() ?? '';
}
