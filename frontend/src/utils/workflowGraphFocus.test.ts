import { describe, expect, it } from 'vitest';
import type { DeWorkflowStep } from '@/types/workbench';
import {
  resolveFocusContextNodeIds,
  resolveWorkflowFocusStep
} from '@/utils/workflowGraphFocus';

function step(
  id: string,
  state: DeWorkflowStep['state'],
  statusLabel?: string
): DeWorkflowStep {
  return {
    id,
    time: '—',
    title: id,
    desc: '',
    role: 'Worker',
    state,
    statusLabel
  };
}

describe('resolveWorkflowFocusStep', () => {
  it('prefers active step', () => {
    const steps = [step('w-mgr', 'done'), step('w-1', 'done'), step('w-2', 'active'), step('w-3', 'pending')];
    expect(resolveWorkflowFocusStep(steps)?.id).toBe('w-2');
  });

  it('prefers awaiting-user step even when state is pending', () => {
    const steps = [
      step('w-mgr', 'done'),
      step('w-1', 'done'),
      step('w-2', 'pending', '待用户处理'),
      step('w-3', 'pending')
    ];
    expect(resolveWorkflowFocusStep(steps)?.id).toBe('w-2');
  });

  it('prefers awaiting-user over later active streaming step', () => {
    const steps = [
      step('w-mgr', 'done'),
      step('w-1', 'active', '待用户处理'),
      step('w-2', 'active', '执行中')
    ];
    expect(resolveWorkflowFocusStep(steps)?.id).toBe('w-1');
  });

  it('falls back to last done including manager', () => {
    const steps = [step('w-mgr', 'done'), step('w-1', 'done'), step('w-2', 'pending')];
    expect(resolveWorkflowFocusStep(steps)?.id).toBe('w-1');
  });

  it('returns manager when only manager is done', () => {
    const steps = [step('w-mgr', 'done'), step('w-1', 'pending')];
    expect(resolveWorkflowFocusStep(steps)?.id).toBe('w-mgr');
  });

  it('returns first step when all pending', () => {
    const steps = [step('w-mgr', 'pending'), step('w-1', 'pending')];
    expect(resolveWorkflowFocusStep(steps)?.id).toBe('w-mgr');
  });
});

describe('resolveFocusContextNodeIds', () => {
  it('returns target with previous and next on linear path', () => {
    const steps = [
      step('w-mgr', 'done'),
      step('w-1', 'done'),
      step('w-2', 'pending', '待用户处理'),
      step('w-3', 'pending')
    ];
    expect(resolveFocusContextNodeIds(steps)).toEqual(['w-1', 'w-2', 'w-3']);
  });

  it('returns target with previous and next for active step', () => {
    const steps = [step('w-mgr', 'done'), step('w-1', 'done'), step('w-2', 'active'), step('w-3', 'pending')];
    expect(resolveFocusContextNodeIds(steps)).toEqual(['w-1', 'w-2', 'w-3']);
  });

  it('returns only target at start boundary', () => {
    const steps = [step('w-mgr', 'active'), step('w-1', 'pending')];
    expect(resolveFocusContextNodeIds(steps)).toEqual(['w-mgr', 'w-1']);
  });

  it('returns only target at end boundary', () => {
    const steps = [step('w-mgr', 'done'), step('w-1', 'done'), step('w-2', 'done')];
    expect(resolveFocusContextNodeIds(steps)).toEqual(['w-1', 'w-2']);
  });
});
