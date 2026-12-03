import type { DeEventDetail, DeEventSummary } from '@/types/workbench';
import {
  canAcceptLifecycle,
  isEventCompleted,
  isPreExecutionLifecycle
} from '@/utils/eventLifecycle';
import { composerHintForHumanAction } from '@/utils/workbenchDisplay';
import type { DePendingHumanAction, DeWorkflowStep } from '@/types/workbench';

export type ComposerMilestoneVariant = 'info' | 'success' | 'danger';

export interface ComposerMilestone {
  variant: ComposerMilestoneVariant;
  title: string;
  text: string;
  showAcceptButton?: boolean;
}

const ACCEPTANCE_TITLE = '项目总结与验收提醒';
const ACCEPTANCE_TEXT =
  '各节点已执行完毕，请查看文件列表并完成验收确认。可继续补充说明；重新规划与重新执行将于后续版本提供。';

export function resolveComposerMilestone(input: {
  event?: DeEventSummary;
  detail: DeEventDetail;
  pendingHumanAction?: DePendingHumanAction;
  waitingHumanStep?: DeWorkflowStep;
  runningStep?: DeWorkflowStep;
  isAgentExecuting: boolean;
}): ComposerMilestone | null {
  const { event, detail, pendingHumanAction, waitingHumanStep, runningStep, isAgentExecuting } =
    input;

  const run = detail.lastWorkflowRun;
  if (run?.status === 'failed') {
    return {
      variant: 'danger',
      title: '执行异常',
      text: run.error?.trim() || '工作流执行失败，请查看消息与流程后重试。'
    };
  }

  if (detail.planningError?.trim()) {
    return {
      variant: 'danger',
      title: '规划生成失败',
      text: detail.planningError.trim()
    };
  }

  if (event && canAcceptLifecycle(event.lifecycle) && !isEventCompleted(event)) {
    return {
      variant: 'success',
      title: ACCEPTANCE_TITLE,
      text: ACCEPTANCE_TEXT,
      showAcceptButton: true
    };
  }

  if (waitingHumanStep || pendingHumanAction) {
    return {
      variant: 'info',
      title:
        waitingHumanStep?.title ??
        pendingHumanAction?.summary?.slice(0, 24) ??
        '待处理',
      text: composerHintForHumanAction(pendingHumanAction)
    };
  }

  if (runningStep) {
    return {
      variant: 'info',
      title: runningStep.title,
      text: '当前节点正在执行。可点击终止按钮打断当前智能体执行。'
    };
  }

  if (isAgentExecuting) {
    return {
      variant: 'info',
      title: '智能体执行中',
      text: '可点击终止按钮打断当前智能体执行。'
    };
  }

  if (event && isEventCompleted(event)) {
    return {
      variant: 'info',
      title: '任务已完成',
      text: '任务已验收完成，会话为只读状态。'
    };
  }

  if (isPreExecutionLifecycle(event?.lifecycle)) {
    return {
      variant: 'info',
      title: '任务编排',
      text: '补充任务说明将发送给 Manager；未 @ 时默认由 Manager 处理。'
    };
  }

  return null;
}
