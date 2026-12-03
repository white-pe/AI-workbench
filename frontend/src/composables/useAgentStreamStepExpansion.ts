import { type MaybeRefOrGetter, toValue } from 'vue';
import type { DeMessageAgent } from '@/types/workbench';
import type { AgentStreamTimelineItem } from '@/utils/workbenchDisplay';

/** 进行中：仅展开时间线上最后一项过程步骤；后续步骤出现即收起上一项。 */
export function isAgentStreamStepExpanded(
  items: AgentStreamTimelineItem[],
  item: AgentStreamTimelineItem,
  messageStatus: DeMessageAgent['status']
): boolean {
  if (messageStatus !== 'running') return false;
  if (item.kind !== 'thought' && item.kind !== 'tool') return false;
  return !items.some((later) => later.sequence > item.sequence);
}

export function useAgentStreamStepExpansion(
  items: MaybeRefOrGetter<AgentStreamTimelineItem[]>,
  messageStatus: MaybeRefOrGetter<DeMessageAgent['status']>
) {
  function stepExpanded(item: AgentStreamTimelineItem): boolean {
    return isAgentStreamStepExpanded(toValue(items), item, toValue(messageStatus));
  }

  return { stepExpanded };
}
