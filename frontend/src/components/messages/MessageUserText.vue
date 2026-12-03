<script setup lang="ts">
import { computed } from 'vue';
import type { DeMessageUserText } from '@/types/workbench';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { buildMentionTextSegments } from '@/utils/mentionTargets';
import MessageFileAttachments from '@/components/messages/MessageFileAttachments.vue';
import { fileItemsForUserMessage } from '@/utils/messageFileAttachments';

const props = defineProps<{ message: DeMessageUserText }>();

const eventStore = useWorkbenchEventStore();

const segments = computed(() =>
  buildMentionTextSegments(
    props.message.text,
    props.message.mentions,
    eventStore.currentDetail?.members
  )
);

const attachmentFiles = computed(() =>
  fileItemsForUserMessage(props.message, eventStore.currentDetail?.files ?? [])
);

const showText = computed(() => Boolean(props.message.text.trim()));
</script>

<template>
  <article class="msg-card msg-card--user">
    <header class="msg-hd">
      <div class="meta">
        <span class="msg-author">{{ message.author }}</span>
      </div>
      <span class="msg-avatar msg-avatar--user">{{ message.author.slice(0, 1) }}</span>
    </header>
    <div class="bubble-wrap">
      <p v-if="showText" class="text">
        <template v-for="(segment, index) in segments" :key="index">
          <span v-if="segment.kind === 'mention'" class="mention-chip">{{ segment.text }}</span>
          <template v-else>{{ segment.text }}</template>
        </template>
      </p>
      <MessageFileAttachments
        v-if="attachmentFiles.length"
        :event-id="eventStore.currentEventId"
        :files="attachmentFiles"
        align="end"
      />
    </div>
  </article>
</template>

<style scoped lang="scss">
.msg-card--user {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  margin-bottom: var(--space-4);
}

.msg-hd {
  justify-content: flex-end;
}

.meta {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
}

.bubble-wrap {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  width: 100%;
  padding-left: var(--msg-indent);
  padding-right: var(--msg-indent);
  box-sizing: border-box;
}

.text {
  margin: 0;
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-primary-border);
  background: var(--color-primary-soft);
  font-size: var(--de-font-base);
  line-height: var(--de-leading-relaxed);
  display: inline-block;
  width: fit-content;
  max-width: 100%;
  box-sizing: border-box;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  box-shadow: var(--shadow-card);
}

.mention-chip {
  color: var(--color-primary);
  font-weight: 600;
}
</style>
