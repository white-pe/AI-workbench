<script setup lang="ts">
import { computed } from 'vue';
import AgentExecutionResultsSection from '@/components/messages/AgentExecutionResultsSection.vue';
import MarkdownContent from '@/components/shared/MarkdownContent.vue';
import { hasStructuredDataToShow } from '@/utils/workbenchDisplay';
import type { DeFileItem, DeMessage, DeWorkflowStep } from '@/types/workbench';
import {
  agentDisplaySummary,
  artifactFilesForNode,
  findAgentMessageForStep
} from '@/utils/workbenchDisplay';

const props = defineProps<{
  step: DeWorkflowStep;
  messages: DeMessage[];
  files: DeFileItem[];
}>();

const emit = defineEmits<{
  viewArtifacts: [];
  scrollToMessage: [messageId: string];
}>();

const linkedMessage = computed(() => findAgentMessageForStep(props.messages, props.step));
const toolCount = computed(
  () =>
    linkedMessage.value?.streamParts?.filter(
      (p) => p.type === 'tool_call' || p.type === 'tool_result'
    ).length ?? 0
);
const artifacts = computed(() => artifactFilesForNode(props.files, props.step.nodeId));
const executionSummary = computed(() => {
  if (linkedMessage.value) {
    return agentDisplaySummary(linkedMessage.value, undefined);
  }
  if (props.step.state === 'active') return '执行中';
  return props.step.latestOutput || '该节点尚未产生输出。';
});
</script>

<template>
  <div class="step-detail">
    <div class="detail-status" :data-state="step.state">
      {{ step.statusLabel || (step.state === 'done' ? '已完成' : step.state === 'active' ? '执行中' : '待执行') }}
    </div>
    <dl class="detail-list">
      <div>
        <dt>执行角色</dt>
        <dd>{{ step.role }}</dd>
      </div>
      <div>
        <dt>节点编号</dt>
        <dd>{{ step.nodeId || step.id }}</dd>
      </div>
      <div v-if="step.agentId">
        <dt>Agent ID</dt>
        <dd>{{ step.agentId }}</dd>
      </div>
      <div>
        <dt>时间</dt>
        <dd>{{ step.startedAt || step.completedAt || step.time }}</dd>
      </div>
    </dl>

    <section class="detail-section">
      <h4>节点任务说明（数字员工执行依据）</h4>
      <MarkdownContent
        v-if="step.desc"
        :source="step.desc"
        preserve-line-breaks
        class="detail-desc msg-summary--markdown"
      />
    </section>

    <section class="detail-section">
      <h4>执行摘要</h4>
      <p>{{ executionSummary }}</p>
      <button
        v-if="linkedMessage"
        type="button"
        class="link-btn"
        @click="emit('scrollToMessage', linkedMessage.id)"
      >
        在中栏定位消息
      </button>
    </section>

    <AgentExecutionResultsSection
      v-if="
        linkedMessage?.protocolParseStatus === 'parsed' &&
        hasStructuredDataToShow(linkedMessage.protocolPayload)
      "
      class="detail-protocol"
      :payload="linkedMessage.protocolPayload"
      parse-status="parsed"
    />

    <section v-if="toolCount" class="detail-section">
      <h4>工具轨迹</h4>
      <p class="muted">共 {{ toolCount }} 条工具调用/结果片段（详见关联消息卡）</p>
    </section>

    <section v-if="artifacts.length" class="detail-section">
      <h4>交付物（{{ artifacts.length }}）</h4>
      <ul class="artifact-list">
        <li v-for="file in artifacts" :key="file.id">
          <span class="artifact-name">{{ file.name }}</span>
          <span v-if="file.description" class="artifact-desc">{{ file.description }}</span>
        </li>
      </ul>
      <button type="button" class="link-btn" @click="emit('viewArtifacts')">在文件 Tab 查看</button>
    </section>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;
@use '@/styles/markdown-content' as md;

.step-detail {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.detail-status {
  @include status-pill('neutral');

  &[data-state='done'] {
    @include status-pill('done');
  }

  &[data-state='active'] {
    @include status-pill('active');
  }
}

.detail-list {
  margin: 0;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 14px;

  div {
    min-width: 0;
  }

  dt {
    font-size: 12px;
    color: var(--color-text-muted);
    margin-bottom: 4px;
  }

  dd {
    margin: 0;
    font-size: 13px;
    color: var(--color-text);
    overflow-wrap: anywhere;
  }
}

.detail-section {
  padding-top: 12px;
  border-top: 1px solid var(--color-border);

  h4 {
    margin: 0 0 6px;
    font-size: 12px;
    color: var(--color-text-secondary);
  }

  p {
    margin: 0;
    font-size: 14px;
    color: var(--color-text);
    line-height: 1.55;
    white-space: pre-wrap;
  }

  .detail-desc {
    font-size: 14px;
    color: var(--color-text);
    line-height: 1.55;
    white-space: normal;

    :deep(.markdown-content) {
      @include md.markdown-content-block;
      font-size: inherit;
      line-height: inherit;
      color: inherit;
    }
  }
}

.json-block {
  margin: 0;
  padding: 10px 12px;
  max-height: 200px;
  overflow: auto;
  @include scroll-panel;
  border-radius: var(--radius-md);
  background: var(--color-surface-2);
  border-left: 3px solid var(--color-primary);
  color: var(--color-text);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.5;
}

.muted {
  font-size: 13px;
  color: var(--color-text-secondary);
}

.error-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  color: var(--color-danger);
  line-height: 1.5;
}

.artifact-list {
  list-style: none;
  margin: 0 0 8px;
  padding: 0;
  display: grid;
  gap: 6px;
}

.artifact-name {
  font-size: 13px;
  font-weight: 600;
}

.artifact-desc {
  display: block;
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-top: 2px;
}

.link-btn {
  margin-top: 8px;
  border: none;
  background: none;
  padding: 0;
  font-size: 12px;
  color: var(--color-primary);
  cursor: pointer;
  text-decoration: underline;
}
</style>
