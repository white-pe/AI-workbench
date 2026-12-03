<script setup lang="ts">
import { computed } from 'vue';
import type { DeMessageAgent, DeMessagePlanning } from '@/types/workbench';
import AgentExecutionResultsSection from '@/components/messages/AgentExecutionResultsSection.vue';
import AgentStreamStepRow from '@/components/messages/AgentStreamStepRow.vue';
import AgentStreamTimeline from '@/components/messages/AgentStreamTimeline.vue';
import BrowserExecutionScreenshots from '@/components/messages/BrowserExecutionScreenshots.vue';
import MessageFileAttachments from '@/components/messages/MessageFileAttachments.vue';
import HumanActionPanel from '@/components/messages/HumanActionPanel.vue';
import MessagePlanningSection from '@/components/messages/MessagePlanningSection.vue';
import MarkdownContent from '@/components/shared/MarkdownContent.vue';
import type { DePendingHumanAction } from '@/types/workbench';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { useAgentStreamStepExpansion } from '@/composables/useAgentStreamStepExpansion';
import {
  agentDisplaySummary,
  buildAgentStreamTimeline,
  humanActionStatusLabel,
  isActivePlanningMessage,
  isHistoricalPlanningMessage,
  isManagerMessage,
  managerClarificationTextFromAgent,
  managerPlanViewFromAgent,
  messageAuthorInitial,
  messageRoleTagText,
  partitionAgentStreamTimeline,
  partitionInterleavedStreamTimeline,
  shouldUseInterleavedStreamLayout,
  resolveAgentPresentation,
  resolveHumanRequestForAgentMessage,
  sendFileItemsForMessage,
  toolNameFromTimelineItem
} from '@/utils/workbenchDisplay';

const props = defineProps<{
  message: DeMessageAgent;
  /** Legacy standalone planning row mapped for old events. */
  legacyPlanning?: DeMessagePlanning;
  pendingAction?: DePendingHumanAction;
  allowHumanUpload?: boolean;
}>();

const eventStore = useWorkbenchEventStore();
const presentation = computed(() => resolveAgentPresentation(props.message));
const planningView = computed((): DeMessagePlanning | null => {
  if (props.legacyPlanning) return props.legacyPlanning;
  return managerPlanViewFromAgent(props.message, eventStore.currentDetail?.members ?? []);
});
const showPlanConfirm = computed(
  () =>
    presentation.value === 'manager_plan' &&
    !!planningView.value &&
    isActivePlanningMessage(
      props.message,
      eventStore.currentMessages,
      eventStore.activePlanMessageId,
      eventStore.canConfirmPlanning
    )
);
const isHistoricalPlan = computed(() =>
  isHistoricalPlanningMessage(
    props.message,
    eventStore.currentMessages,
    eventStore.activePlanMessageId,
    eventStore.canConfirmPlanning
  )
);

const workflowRun = computed(() => eventStore.currentDetail?.lastWorkflowRun ?? null);
const timeline = computed(() => buildAgentStreamTimeline(props.message));
const useInterleaved = computed(() => shouldUseInterleavedStreamLayout(props.message));
const interleavedPartition = computed(() => partitionInterleavedStreamTimeline(timeline.value));
const streamItems = computed(() => interleavedPartition.value.streamItems);
const footerOutcomeItems = computed(() => interleavedPartition.value.footerItems);
const partitionedTimeline = computed(() => partitionAgentStreamTimeline(timeline.value));
const processItems = computed(() => partitionedTimeline.value.processItems);
const outcomeItems = computed(() => partitionedTimeline.value.outcomeItems);
const { stepExpanded } = useAgentStreamStepExpansion(
  streamItems,
  () => props.message.status
);
const visibleSummary = computed(() => agentDisplaySummary(props.message, workflowRun.value));
const clarificationText = computed(() => managerClarificationTextFromAgent(props.message));
const humanRequest = computed(() =>
  resolveHumanRequestForAgentMessage(props.message, props.pendingAction)
);
const showHumanActionPanel = computed(
  () => Boolean(humanRequest.value?.id && workflowRun.value?.converterPipeline)
);
const sendFileItems = computed(() =>
  sendFileItemsForMessage(props.message, eventStore.currentDetail?.files ?? [])
);
const hasSendFileToolSteps = computed(() =>
  streamItems.value.some(
    (item) => item.kind === 'tool' && toolNameFromTimelineItem(item) === 'send_file_to_user'
  )
);
const showProtocolFailureHint = computed(
  () =>
    props.message.protocolParseStatus === 'invalid' ||
    (props.message.protocolParseStatus === 'missing' && props.message.executionPhase === 'converter')
);
const protocolFailureHint = computed(() => {
  const summary = (props.message.summary ?? '').trim();
  if (props.message.executionPhase === 'converter' && summary === 'converter_timeout') {
    return '协议转换超时（Manager 未在时限内返回完整 JSON）。';
  }
  if (props.message.protocolParseStatus === 'missing') {
    return '协议转换失败。';
  }
  return '未能生成有效执行结果。';
});
const roleTag = computed(() => messageRoleTagText(props.message.authorRole, props.message.actorType));
const avatarInitial = computed(() => messageAuthorInitial(props.message.author));
const managerAvatar = computed(() =>
  isManagerMessage(props.message.actorType, props.message.authorRole)
);
const outcomeSections = computed(() => {
  const items = useInterleaved.value ? footerOutcomeItems.value : outcomeItems.value;
  return items.filter((item) => item.kind === 'protocol');
});
const showOutcomeSections = computed(() => {
  if (!outcomeSections.value.length) return false;
  return (
    presentation.value === 'agent_result' ||
    presentation.value === 'invalid' ||
    (presentation.value === 'plain' && outcomeSections.value.length > 0)
  );
});
</script>

<template>
  <article class="msg-card">
    <header class="msg-hd">
      <span
        class="msg-avatar"
        :class="{ 'msg-avatar--manager': managerAvatar }"
      >{{ avatarInitial }}</span>
      <div class="msg-hd-meta">
        <span class="msg-author">{{ message.author }}</span>
        <span v-if="roleTag" class="msg-role-tag">{{ roleTag }}</span>
        <span v-if="isHistoricalPlan" class="msg-role-tag msg-role-tag--muted">历史版本</span>
        <span v-if="message.status === 'running'" class="msg-badge msg-badge--running">{{ message.statusLabel }}</span>
        <span v-else-if="humanRequest" class="msg-badge msg-badge--pending">
          {{ humanActionStatusLabel(humanRequest.status) }}
        </span>
        <span v-else-if="message.statusLabel === '已终止'" class="msg-badge msg-badge--terminated">{{ message.statusLabel }}</span>
      </div>
    </header>
    <div class="msg-body">
      <template v-if="useInterleaved">
        <AgentStreamTimeline
          v-if="streamItems.length"
          :message="message"
          :items="streamItems"
          :files="eventStore.currentDetail?.files ?? []"
          :event-id="eventStore.currentEventId"
          :run="workflowRun"
          :members="eventStore.currentDetail?.members"
          :send-file-ingest-states="eventStore.sendFileIngestByRef"
          :screenshot-access-by-path="eventStore.screenshotAccessByPath"
        />
        <MessageFileAttachments
          v-if="sendFileItems.length && !hasSendFileToolSteps"
          :event-id="eventStore.currentEventId"
          :files="sendFileItems"
        />
        <MarkdownContent
          v-if="visibleSummary && !streamItems.length"
          :source="visibleSummary"
          :mentions="message.mentions"
          :members="eventStore.currentDetail?.members"
          class="msg-summary msg-summary--markdown"
        />

        <p v-if="showProtocolFailureHint" class="msg-invalid-hint">
          {{ protocolFailureHint }}
        </p>
      </template>

      <template v-else>
        <MarkdownContent
          v-if="visibleSummary"
          :source="visibleSummary"
          :mentions="message.mentions"
          :members="eventStore.currentDetail?.members"
          class="msg-summary msg-summary--markdown"
        />

        <p v-if="showProtocolFailureHint" class="msg-invalid-hint">
          {{ protocolFailureHint }}
        </p>

        <div
          v-if="processItems.length"
          class="agent-stream-process-timeline"
        >
          <AgentStreamStepRow
            v-for="item in processItems"
            :key="item.id"
            :item="item"
            :expanded="stepExpanded(item)"
          />
        </div>

        <BrowserExecutionScreenshots
          :event-id="eventStore.currentEventId"
          :stream-parts="message.streamParts"
          :screenshot-access-by-path="eventStore.screenshotAccessByPath"
        />

        <MessageFileAttachments
          v-if="sendFileItems.length"
          :event-id="eventStore.currentEventId"
          :files="sendFileItems"
        />
      </template>

      <AgentExecutionResultsSection
        v-if="showOutcomeSections"
        :payload="message.protocolPayload"
        parse-status="parsed"
      />

      <section
        v-if="clarificationText && presentation === 'manager_clarification'"
        class="embedded-clarification"
      >
        <h3 class="clarification-title">需补充信息</h3>
        <MarkdownContent
          :source="clarificationText"
          :mentions="message.mentions"
          :members="eventStore.currentDetail?.members"
          class="msg-summary msg-summary--markdown"
        />
      </section>

      <MessagePlanningSection
        v-if="planningView && (presentation === 'manager_plan' || legacyPlanning)"
        :message="planningView"
        :show-confirm="showPlanConfirm"
        class="embedded-planning"
      />

      <HumanActionPanel
        v-if="showHumanActionPanel"
        :action="humanRequest!"
        :allow-upload="allowHumanUpload"
      />
    </div>
  </article>
</template>

<style scoped lang="scss">
@use './agent-stream-step.scss';

.msg-body > :deep(.msg-summary--markdown + .agent-stream-process-timeline) {
  margin-top: var(--space-1);
}

.msg-body > :deep(.msg-summary--markdown:has(+ .agent-stream-process-timeline)) {
  margin-bottom: var(--space-1);
}

.embedded-planning,
.embedded-clarification {
  margin-top: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
}

.clarification-title {
  margin: 0 0 var(--space-3);
  font-family: var(--font-display);
  font-size: var(--de-font-md);
  font-weight: 700;
  letter-spacing: -0.02em;
}

.msg-role-tag--muted {
  color: var(--color-text-muted);
  font-weight: 500;
}

</style>
