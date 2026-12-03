<script setup lang="ts">
import type { DeMessagePlanning } from '@/types/workbench';
import MessagePlanningSection from '@/components/messages/MessagePlanningSection.vue';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import {
  isActivePlanningMessage,
  isManagerMessage,
  messageAuthorInitial,
  messageRoleTagText
} from '@/utils/workbenchDisplay';

defineProps<{ message: DeMessagePlanning }>();

const eventStore = useWorkbenchEventStore();
</script>

<template>
  <article class="msg-card">
    <header class="msg-hd">
      <span
        class="msg-avatar"
        :class="{ 'msg-avatar--manager': isManagerMessage(undefined, message.authorRole) }"
      >{{ messageAuthorInitial(message.author) }}</span>
      <div class="msg-hd-meta">
        <span class="msg-author">{{ message.author }}</span>
        <span v-if="messageRoleTagText(message.authorRole)" class="msg-role-tag">
          {{ messageRoleTagText(message.authorRole) }}
        </span>
      </div>
    </header>
    <div class="msg-body planning">
      <MessagePlanningSection
        :message="message"
        :show-confirm="
          isActivePlanningMessage(
            message,
            eventStore.currentMessages,
            eventStore.activePlanMessageId,
            eventStore.canConfirmPlanning
          )
        "
      />
    </div>
  </article>
</template>

<style scoped lang="scss">
.planning {
  width: fit-content;
}
</style>
