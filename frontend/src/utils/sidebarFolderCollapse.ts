import { getCurrentUserId } from '@/utils/sessionIdentity';

const KEY_PREFIX = 'linli.sidebar.folderCollapsed.';

function storageKey(): string {
  return `${KEY_PREFIX}${getCurrentUserId()}`;
}

export function readFolderCollapsedMap(): Record<string, boolean> {
  if (typeof localStorage === 'undefined') return {};
  try {
    const raw = localStorage.getItem(storageKey());
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, boolean>;
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

export function writeFolderCollapsed(folderId: string, collapsed: boolean): void {
  if (typeof localStorage === 'undefined') return;
  const map = readFolderCollapsedMap();
  if (collapsed) {
    map[folderId] = true;
  } else {
    delete map[folderId];
  }
  localStorage.setItem(storageKey(), JSON.stringify(map));
}

export function isFolderCollapsed(folderId: string): boolean {
  return Boolean(readFolderCollapsedMap()[folderId]);
}
