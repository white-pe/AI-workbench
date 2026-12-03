import { ref, type Ref } from 'vue';

export type SidebarDragKind = 'event' | 'folder';

export interface SidebarDragPayload {
  kind: SidebarDragKind;
  id: string;
}

export type FolderReorderPosition = 'before' | 'after';

export interface FolderReorderIndicator {
  targetFolderId: string;
  position: FolderReorderPosition;
}

export const sidebarDragPayload: Ref<SidebarDragPayload | null> = ref(null);
export const activeDropZoneId: Ref<string | null> = ref(null);
export const folderReorderIndicator: Ref<FolderReorderIndicator | null> = ref(null);

export function isSessionDrag(): boolean {
  return sidebarDragPayload.value?.kind === 'event';
}

export function isFolderDrag(): boolean {
  return sidebarDragPayload.value?.kind === 'folder';
}

export function setSidebarDragPayload(payload: SidebarDragPayload | null): void {
  sidebarDragPayload.value = payload;
}

export function setActiveDropZone(zoneId: string | null): void {
  if (!isSessionDrag()) return;
  activeDropZoneId.value = zoneId;
}

export function clearDropHighlight(): void {
  activeDropZoneId.value = null;
}

export function setFolderReorderIndicator(indicator: FolderReorderIndicator | null): void {
  if (!isFolderDrag()) return;
  folderReorderIndicator.value = indicator;
}

export function clearFolderReorderIndicator(): void {
  folderReorderIndicator.value = null;
}

export function resetSidebarDragState(): void {
  sidebarDragPayload.value = null;
  clearDropHighlight();
  clearFolderReorderIndicator();
}

function shouldLeaveZone(event: DragEvent): boolean {
  const related = event.relatedTarget as Node | null;
  const current = event.currentTarget as Node | null;
  if (!current) return true;
  if (related && current.contains(related)) return false;
  return true;
}

export function folderDropZoneId(folderId: string): string {
  return `folder:${folderId}`;
}

export function computeFolderReorderIds(
  ids: string[],
  draggedId: string,
  targetId: string,
  position: FolderReorderPosition
): string[] {
  const next = ids.filter((id) => id !== draggedId);
  let insertAt = next.indexOf(targetId);
  if (insertAt < 0) return ids;
  if (position === 'after') insertAt += 1;
  next.splice(insertAt, 0, draggedId);
  return next;
}

export interface SidebarDropZoneHandlers {
  onDragOver: (event: DragEvent) => void;
  onDragLeave: (event: DragEvent) => void;
}

export function createDropZoneHandlers(zoneId: string): SidebarDropZoneHandlers {
  return {
    onDragOver(event: DragEvent) {
      if (!isSessionDrag()) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
      setActiveDropZone(zoneId);
    },
    onDragLeave(event: DragEvent) {
      if (!shouldLeaveZone(event)) return;
      if (activeDropZoneId.value === zoneId) {
        setActiveDropZone(null);
      }
    }
  };
}

export function createFolderReorderTargetHandlers(folderId: string): SidebarDropZoneHandlers {
  return {
    onDragOver(event: DragEvent) {
      if (!isFolderDrag()) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';

      const draggedId = sidebarDragPayload.value?.id;
      if (!draggedId || draggedId === folderId) {
        setFolderReorderIndicator(null);
        return;
      }

      const current = event.currentTarget as HTMLElement | null;
      if (!current) return;
      const rect = current.getBoundingClientRect();
      const position: FolderReorderPosition =
        event.clientY < rect.top + rect.height / 2 ? 'before' : 'after';
      setFolderReorderIndicator({ targetFolderId: folderId, position });
    },
    onDragLeave(event: DragEvent) {
      if (!shouldLeaveZone(event)) return;
      const indicator = folderReorderIndicator.value;
      if (indicator?.targetFolderId === folderId) {
        setFolderReorderIndicator(null);
      }
    }
  };
}

let dragEndListenerBound = false;

export function ensureSidebarDragEndListener(): void {
  if (dragEndListenerBound || typeof document === 'undefined') return;
  document.addEventListener('dragend', resetSidebarDragState);
  dragEndListenerBound = true;
}

export function readDraggedEventId(event: DragEvent): string | null {
  const fromTransfer = event.dataTransfer?.getData('text/plain');
  if (fromTransfer) return fromTransfer;
  if (sidebarDragPayload.value?.kind === 'event') return sidebarDragPayload.value.id;
  return null;
}
