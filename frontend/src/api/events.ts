import { apiFetch } from './client';
import type {
  DeCreateEventPayload,
  DeEventDetail,
  DeEventDetailCore,
  DeEventSummary,
  DeEventWorkflowFragment,
  DeGuideSubmitResponse,
  DeMessage,
  DeMessageMention,
  DeSubmitGuidePayload,
  DeHumanActionResolvePayload,
  DeHumanActionResolveResponse,
  DeUserMessageResponse
} from '@/types/workbench';

export function listEvents() {
  return apiFetch<DeEventSummary[]>('/events');
}

export function getEventCore(id: string) {
  return apiFetch<DeEventDetailCore>(`/events/${id}`);
}

export function getEventMessages(id: string) {
  return apiFetch<DeMessage[]>(`/events/${id}/messages`);
}

export function getEventWorkflow(id: string) {
  return apiFetch<DeEventWorkflowFragment>(`/events/${id}/workflow`);
}

/** Full detail including messages/workflow/files (legacy ?legacy=1). */
export function getEventLegacy(id: string) {
  return apiFetch<DeEventDetail>(`/events/${id}?legacy=1`);
}

export function getEvent(id: string) {
  return getEventLegacy(id);
}

export function createEvent(payload: DeCreateEventPayload | string) {
  const body =
    typeof payload === 'string'
      ? { title: payload, managerId: 'manager_default', agentIds: [] as string[] }
      : payload;
  return apiFetch<DeEventSummary>('/events', {
    method: 'POST',
    body: JSON.stringify(body)
  });
}

export function createGuideDraftEvent() {
  return apiFetch<DeEventSummary>('/events', {
    method: 'POST',
    body: JSON.stringify({ guideDraft: true })
  });
}

export function submitGuide(eventId: string, payload: DeSubmitGuidePayload) {
  return apiFetch<DeGuideSubmitResponse>(`/events/${eventId}/submit-guide`, {
    method: 'POST',
    body: JSON.stringify(payload)
  });
}

export function patchEvent(
  eventId: string,
  payload: { title?: string; dataSourceId?: string | null }
) {
  return apiFetch<DeEventSummary>(`/events/${eventId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });
}

export function deleteEvent(eventId: string) {
  return apiFetch<void>(`/events/${eventId}`, {
    method: 'DELETE'
  });
}

export function sendMessage(
  eventId: string,
  payload: { text?: string; mentions?: DeMessageMention[]; fileIds?: string[] }
) {
  return apiFetch<DeUserMessageResponse>(`/events/${eventId}/messages`, {
    method: 'POST',
    body: JSON.stringify(payload)
  });
}

export function resolveHumanAction(
  eventId: string,
  actionId: string,
  payload: DeHumanActionResolvePayload
) {
  return apiFetch<DeHumanActionResolveResponse>(
    `/events/${eventId}/human-actions/${actionId}/resolve`,
    {
      method: 'POST',
      body: JSON.stringify(payload)
    }
  );
}

export function confirmPlanning(eventId: string) {
  return apiFetch<DeEventSummary>(`/events/${eventId}/confirm-planning`, {
    method: 'POST'
  });
}

export function acceptEvent(eventId: string) {
  return apiFetch<DeEventSummary>(`/events/${eventId}/accept`, {
    method: 'POST'
  });
}

export function cancelExecution(eventId: string) {
  return apiFetch<{ status: 'cancelled'; message: string; runId?: string | null }>(
    `/events/${eventId}/cancel-execution`,
    {
      method: 'POST'
    }
  );
}
