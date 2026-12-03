import type { DeRiskMonitorMode } from '@/types/workbench';

const MODE_LABELS: Record<DeRiskMonitorMode, string> = {
  off: '关闭',
  strict: '严格',
  loose: '宽松'
};

export function riskMonitorModeLabel(mode?: DeRiskMonitorMode | null): string {
  if (!mode) return MODE_LABELS.strict;
  return MODE_LABELS[mode] ?? MODE_LABELS.strict;
}

export function riskMonitorButtonLabel(mode?: DeRiskMonitorMode | null): string {
  return `风险监控·${riskMonitorModeLabel(mode)}`;
}

export const RISK_MONITOR_MODE_OPTIONS: Array<{
  value: DeRiskMonitorMode;
  label: string;
  description: string;
}> = [
  {
    value: 'strict',
    label: '严格',
    description: '任务提交、规划确认、每节点前后、异常与总结前均审查'
  },
  {
    value: 'loose',
    label: '宽松',
    description: '仅在任务提交与流程结束总结前审查'
  },
  {
    value: 'off',
    label: '关闭',
    description: '不挂载风险监控智能体、不触发旁路审查'
  }
];
