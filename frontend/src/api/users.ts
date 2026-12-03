import { apiFetch } from '@/api/client';
import type { DeUserSettings, DeUserSummary } from '@/types/workbench';

export async function getMe() {
  return apiFetch<DeUserSettings>('/users/me');
}

export async function patchMeSettings(payload: Partial<DeUserSettings>) {
  return apiFetch<DeUserSettings>('/users/me/settings', {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });
}

export interface ListUsersParams {
  q?: string;
  deptId?: number;
  limit?: number;
}

export async function listUsers(params: ListUsersParams = {}): Promise<DeUserSummary[]> {
  const search = new URLSearchParams();
  if (params.q?.trim()) search.set('q', params.q.trim());
  if (params.deptId != null && Number.isFinite(params.deptId)) {
    search.set('deptId', String(params.deptId));
  }
  if (params.limit != null) search.set('limit', String(params.limit));
  const qs = search.toString();
  const response = await apiFetch<{ items: DeUserSummary[] }>(`/users${qs ? `?${qs}` : ''}`);
  return response.items;
}
