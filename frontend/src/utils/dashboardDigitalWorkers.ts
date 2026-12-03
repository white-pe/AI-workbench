import type {
  DeDashboardDigitalWorkersAgentRow,
  DeDashboardDigitalWorkersSnapshot
} from '@/types/dashboard';

export function formatDigitalWorkersRate(value: number | null | undefined): string {
  if (value == null) return '—';
  return `${Math.round(value * 1000) / 10}%`;
}

export function formatDigitalWorkersDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—';
  if (seconds < 60) return `${seconds}s`;
  const minutes = seconds / 60;
  if (minutes < 10) return `${minutes.toFixed(1)}m`;
  return `${Math.round(minutes)}m`;
}

export function displayStatusLabel(status: string): string {
  if (status === 'running') return '运行中';
  if (status === 'online') return '在线';
  if (status === 'offline') return '离线';
  return status;
}

export function displayStatusPillClass(status: string): string {
  return `digital-workers-status-pill digital-workers-status-pill--${status}`;
}

export function resolveSelectedAgentRow(
  snapshot: DeDashboardDigitalWorkersSnapshot,
  selectedAgentId: string | null
): DeDashboardDigitalWorkersAgentRow | null {
  if (!selectedAgentId) return null;
  return snapshot.agents.find((row) => row.id === selectedAgentId) ?? null;
}

export type DigitalWorkersExecutionContext = {
  label: string;
  stepSuccessRate: number | null;
  averageDurationSeconds: number | null;
  pendingStepCount: number;
};

export function resolveExecutionContext(
  snapshot: DeDashboardDigitalWorkersSnapshot,
  selectedAgentId: string | null
): DigitalWorkersExecutionContext {
  const row = resolveSelectedAgentRow(snapshot, selectedAgentId);
  if (row) {
    return {
      label: row.label,
      stepSuccessRate: row.stepSuccessRate,
      averageDurationSeconds: row.averageDurationSeconds,
      pendingStepCount: row.pendingStepCount
    };
  }
  return snapshot.executionSummary;
}

export function agentSelectOptions(snapshot: DeDashboardDigitalWorkersSnapshot) {
  return snapshot.agents.map((row) => ({ value: row.id, label: row.label }));
}
