<script setup lang="ts">
import { computed } from 'vue';
import type { DeFileItem, DeMessageAgent, DeScreenshotAccessState, DeSendFileIngestState, DeStreamPart, DeWorkflowRunView } from '@/types/workbench';
import AgentStreamStepRow from '@/components/messages/AgentStreamStepRow.vue';
import BrowserExecutionScreenshots from '@/components/messages/BrowserExecutionScreenshots.vue';
import MessageFileAttachments from '@/components/messages/MessageFileAttachments.vue';
import SendFileLoadingPlaceholder from '@/components/messages/SendFileLoadingPlaceholder.vue';
import MarkdownContent from '@/components/shared/MarkdownContent.vue';
import { buildBrowserExecutionScreenshotsForToolParts } from '@/utils/browserScreenshots';
import { useAgentStreamStepExpansion } from '@/composables/useAgentStreamStepExpansion';
import {
  pendingSendFilesForToolTimelineItem,
  sendFileItemsForToolTimelineItem,
  textSegmentDisplayBody,
  toolNameFromTimelineItem,
  type AgentStreamTimelineItem
} from '@/utils/workbenchDisplay';

const props = defineProps<{
  message: DeMessageAgent;
  items: AgentStreamTimelineItem[];
  files: DeFileItem[];
  eventId: string;
  run?: DeWorkflowRunView | null;
  members?: import('@/types/workbench').DeMember[];
  sendFileIngestStates?: Record<string, DeSendFileIngestState>;
  screenshotAccessByPath?: Record<string, DeScreenshotAccessState>;
}>();

const ingestStates = computed(() => props.sendFileIngestStates ?? {});

const { stepExpanded } = useAgentStreamStepExpansion(
  () => props.items,
  () => props.message.status
);

function hasToolInlineAttach(item: AgentStreamTimelineItem): boolean {
  if (item.kind !== 'tool') return false;
  if (isSendFileTool(item)) {
    if (
      sendFileItemsForToolTimelineItem(
        props.message,
        props.files,
        item,
        ingestStates.value,
        props.eventId
      ).length
    ) {
      return true;
    }
    if (pendingSendFilesForToolTimelineItem(props.message, props.files, ingestStates.value, props.eventId, item).length) {
      return true;
    }
  }
  return isBrowserUseTool(item) && browserScreenshotsForTool(item).length > 0;
}

function toolStreamParts(item: AgentStreamTimelineItem): DeStreamPart[] {
  return [item.toolCall, item.toolResult].filter((part): part is DeStreamPart => !!part);
}

function browserScreenshotsForTool(item: AgentStreamTimelineItem) {
  return buildBrowserExecutionScreenshotsForToolParts(item.toolCall, item.toolResult);
}

function isBrowserUseTool(item: AgentStreamTimelineItem): boolean {
  return item.kind === 'tool' && toolNameFromTimelineItem(item) === 'browser_use';
}

function isSendFileTool(item: AgentStreamTimelineItem): boolean {
  return item.kind === 'tool' && toolNameFromTimelineItem(item) === 'send_file_to_user';
}
</script>

<template>
  <div class="agent-stream-timeline">
    <template v-for="item in items" :key="item.id">
      <MarkdownContent
        v-if="item.kind === 'text' && item.part"
        :source="textSegmentDisplayBody(item.part, message, run)"
        :mentions="message.mentions"
        :members="members"
        class="agent-stream-text-block msg-summary msg-summary--markdown"
      />

      <AgentStreamStepRow
        v-else-if="item.kind === 'thought' || item.kind === 'tool' || item.kind === 'status' || item.kind === 'system_retry'"
        :item="item"
        :expanded="stepExpanded(item)"
      />

      <div v-if="hasToolInlineAttach(item)" class="agent-stream-inline-attach">
        <BrowserExecutionScreenshots
          v-if="isBrowserUseTool(item) && browserScreenshotsForTool(item).length"
          :event-id="eventId"
          :stream-parts="toolStreamParts(item)"
          :screenshot-access-by-path="screenshotAccessByPath"
          compact
        />
        <MessageFileAttachments
          v-if="
            isSendFileTool(item) &&
            sendFileItemsForToolTimelineItem(message, files, item, ingestStates, eventId).length
          "
          :event-id="eventId"
          :files="sendFileItemsForToolTimelineItem(message, files, item, ingestStates, eventId)"
          compact
        />
        <SendFileLoadingPlaceholder
          v-if="isSendFileTool(item) && pendingSendFilesForToolTimelineItem(message, files, ingestStates, eventId, item).length"
          :items="pendingSendFilesForToolTimelineItem(message, files, ingestStates, eventId, item)"
          compact
        />
      </div>
    </template>
  </div>
</template>

<style scoped lang="scss">
@use './agent-stream-step.scss';
</style>
