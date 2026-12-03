import { apiFetch } from './client';
import type {
  DeAgentRunStatus,
  DeDashboardDigitalWorkersSnapshot,
  DeDashboardHumanInLoopSnapshot,
  DeDashboardCollaborationFilesSnapshot,
  DeDashboardRiskComplianceSnapshot,
  DeDashboardOverviewSnapshot,
  DeDashboardSnapshot,
  DeDashboardWorkflowExecutionSnapshot
} from '@/types/dashboard';

export interface DashboardQuery {
  status?: DeAgentRunStatus | 'all';
  limitWorkers?: number;
  limitRisks?: number;
}

function buildDashboardQueryParams(query: DashboardQuery): string {
  const params = new URLSearchParams();
  if (query.status) params.set('status', query.status);
  if (query.limitWorkers != null) params.set('limitWorkers', String(query.limitWorkers));
  if (query.limitRisks != null) params.set('limitRisks', String(query.limitRisks));
  return params.toString();
}

export function getEventDashboardSnapshot(eventId: string, query: DashboardQuery = {}) {
  const suffix = buildDashboardQueryParams(query);
  return apiFetch<DeDashboardSnapshot>(
    `/dashboard/${encodeURIComponent(eventId)}${suffix ? `?${suffix}` : ''}`
  );
}

export function getDashboardOverviewSnapshot() {
  return apiFetch<DeDashboardOverviewSnapshot>('/dashboard/overview');
}

export function getDashboardWorkflowExecutionSnapshot() {
  return apiFetch<DeDashboardWorkflowExecutionSnapshot>('/dashboard/workflow-execution');
}

export function getDashboardDigitalWorkersSnapshot() {
  return apiFetch<DeDashboardDigitalWorkersSnapshot>('/dashboard/digital-workers');
}

export function getDashboardHumanInLoopSnapshot() {
  return apiFetch<DeDashboardHumanInLoopSnapshot>('/dashboard/human-in-the-loop');
}

export function getDashboardRiskComplianceSnapshot() {
  return apiFetch<DeDashboardRiskComplianceSnapshot>('/dashboard/risk-compliance');
}

export function getDashboardCollaborationFilesSnapshot() {
  return apiFetch<DeDashboardCollaborationFilesSnapshot>('/dashboard/collaboration-files');
}
