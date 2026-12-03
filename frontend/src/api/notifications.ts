import { apiFetch } from '@/api/client';
import type { DeNotificationItem, DeNotificationListResponse } from '@/types/workbench';

export async function listNotifications(unreadOnly = false, limit = 50) {
  const query = new URLSearchParams({
    unreadOnly: unreadOnly ? 'true' : 'false',
    limit: String(limit)
  });
  return apiFetch<DeNotificationListResponse>(`/notifications?${query.toString()}`);
}

export async function markNotificationRead(notificationId: string) {
  return apiFetch<DeNotificationItem>(`/notifications/${notificationId}/read`, {
    method: 'PATCH'
  });
}

export async function readAllNotifications() {
  return apiFetch<{ updated: number }>('/notifications/read-all', {
    method: 'POST'
  });
}
