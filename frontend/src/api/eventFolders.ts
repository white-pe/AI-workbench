import { apiFetch } from './client';
import type { DeEventFolder, DeEventFolderLayout } from '@/types/workbench';

export function listEventFolders() {
  return apiFetch<DeEventFolderLayout>('/event-folders');
}

export function createEventFolder(name: string) {
  return apiFetch<DeEventFolder>('/event-folders', {
    method: 'POST',
    body: JSON.stringify({ name })
  });
}

export function renameEventFolder(folderId: string, name: string) {
  return apiFetch<DeEventFolder>(`/event-folders/${folderId}`, {
    method: 'PATCH',
    body: JSON.stringify({ name })
  });
}

export function deleteEventFolder(folderId: string) {
  return apiFetch<void>(`/event-folders/${folderId}`, {
    method: 'DELETE'
  });
}

export function reorderEventFolders(orderedIds: string[]) {
  return apiFetch<DeEventFolderLayout>('/event-folders/order', {
    method: 'PUT',
    body: JSON.stringify({ orderedIds })
  });
}

export function assignEventFolder(eventId: string, folderId: string | null) {
  return apiFetch<void>(`/events/${eventId}/folder`, {
    method: 'PUT',
    body: JSON.stringify({ folderId })
  });
}
