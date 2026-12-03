import type { DeWorkflowEdge, DeWorkflowStep } from '@/types/workbench';
import { WORKFLOW_STEP_LABELS_AWAITING_USER } from '@/utils/workbenchDisplay';
import { workflowMainPathStepIds } from '@/utils/workflowGraphAdapter';

function stepStatusLabel(step: DeWorkflowStep): string {
  return (step.statusLabel ?? '').trim();
}

/** 进入空间模式时应聚焦的「进行中」节点（含待用户处理等人机协同暂停）。 */
export function isWorkflowStepFocusTarget(step: DeWorkflowStep): boolean {
  if (step.state === 'active') return true;
  const label = stepStatusLabel(step);
  if (label.includes('待用户')) return true;
  return WORKFLOW_STEP_LABELS_AWAITING_USER.has(label);
}

export function resolveWorkflowFocusStep(steps: DeWorkflowStep[]): DeWorkflowStep | null {
  if (!steps.length) return null;

  const awaitingUser = steps.find((s) => stepStatusLabel(s).includes('待用户'));
  if (awaitingUser) return awaitingUser;

  const inProgress = steps.find(isWorkflowStepFocusTarget);
  if (inProgress) return inProgress;

  for (let i = steps.length - 1; i >= 0; i -= 1) {
    if (steps[i].state === 'done') return steps[i];
  }

  return steps[0] ?? null;
}

export function resolveFocusContextNodeIds(
  steps: DeWorkflowStep[],
  workflowEdges?: DeWorkflowEdge[]
): string[] {
  const target = resolveWorkflowFocusStep(steps);
  if (!target) return [];

  const mainPathIds = workflowMainPathStepIds(steps, workflowEdges);
  const index = mainPathIds.indexOf(target.id);
  if (index < 0) return [target.id];

  const ids: string[] = [];
  if (index > 0) ids.push(mainPathIds[index - 1]);
  ids.push(mainPathIds[index]);
  if (index < mainPathIds.length - 1) ids.push(mainPathIds[index + 1]);
  return ids;
}
