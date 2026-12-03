<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { Cpu, Tools } from '@element-plus/icons-vue';
import MarkdownContent from '@/components/shared/MarkdownContent.vue';
import type { DeStreamPart } from '@/types/workbench';
import {
  processTimelineItemSummary,
  type AgentStreamTimelineItem
} from '@/utils/workbenchDisplay';

const props = defineProps<{
  item: AgentStreamTimelineItem;
  /** 父级根据时间线推进控制展开（非消息全局 done）。 */
  expanded: boolean;
}>();

const open = ref(props.expanded);

watch(
  () => props.expanded,
  (expanded) => {
    open.value = expanded;
  }
);

const summaryLabel = computed(() => processTimelineItemSummary(props.item));

const isTool = computed(() => props.item.kind === 'tool');
const isThought = computed(() => props.item.kind === 'thought');

function formatValue(value: unknown) {
  if (value === undefined || value === null || value === '') return '无';
  if (typeof value === 'string') return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function toolPayloadText(part: DeStreamPart): string {
  return formatValue(part.toolOutput ?? part.content);
}

function toolCallDisplay(part: DeStreamPart): string {
  const payload = formatValue(part.toolInput);
  if (payload !== '无') return payload;
  if (part.status === 'running') return '参数生成中…';
  return '无';
}

const hasExpandableBody = computed(() => {
  if (props.item.kind === 'thought') return !!props.item.part?.content?.trim();
  if (props.item.kind === 'tool') {
    return !!(props.item.toolCall || props.item.toolResult);
  }
  return false;
});
</script>

<template>
  <details
    v-if="(isThought || isTool) && hasExpandableBody"
    class="agent-stream-step"
    :class="{ 'is-done': !expanded }"
    :open="open"
    @toggle="open = ($event.target as HTMLDetailsElement).open"
  >
    <summary>
      <span class="step-icon" aria-hidden="true">
        <el-icon><Cpu v-if="isThought" /><Tools v-else /></el-icon>
      </span>
      <span class="step-label" :class="{ 'step-label--tool': isTool }">{{ summaryLabel }}</span>
    </summary>
    <div v-if="isThought && item.part" class="step-body">
      <MarkdownContent
        :source="item.part.content ?? ''"
        class="step-text msg-summary--markdown"
      />
    </div>
    <div v-else-if="isTool" class="step-body">
      <template v-if="item.toolCall">
        <p class="step-section-title">调用参数</p>
        <pre class="step-payload">{{ toolCallDisplay(item.toolCall) }}</pre>
      </template>
      <template v-if="item.toolResult">
        <p class="step-section-title">执行结果</p>
        <pre class="step-payload">{{ toolPayloadText(item.toolResult) }}</pre>
      </template>
    </div>
  </details>

  <p v-else-if="isThought || isTool" class="agent-stream-step-line">
    <span class="step-icon" aria-hidden="true">
      <el-icon><Cpu v-if="isThought" /><Tools v-else /></el-icon>
    </span>
    <span :class="{ 'step-label--tool': isTool }">{{ summaryLabel }}</span>
  </p>

  <p
    v-else-if="item.kind === 'system_retry' && item.part"
    class="system-retry-line"
    role="status"
  >
    {{ summaryLabel }}
  </p>

  <p
    v-else-if="item.kind === 'status' && item.part"
    :class="['msg-status-line', item.part.type]"
  >
    {{ summaryLabel }}：{{ item.part.content || item.part.status }}
  </p>
</template>

<style scoped lang="scss">
@use './agent-stream-step.scss';

.system-retry-line {
  margin: var(--de-space-2) 0;
  padding: 8px 10px;
  border-radius: var(--de-radius-md);
  background: var(--de-warning-bg);
  color: var(--de-warning);
  font-size: var(--de-font-sm);
}
</style>
