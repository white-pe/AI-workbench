<script setup lang="ts">
import { computed } from 'vue';
import type { DeFileItem } from '@/types/workbench';
import MessageFileImagePreview from '@/components/messages/MessageFileImagePreview.vue';
import SendFileCard from '@/components/messages/SendFileCard.vue';
import { isImageFile } from '@/utils/messageFileAttachments';

const props = defineProps<{
  eventId: string;
  files: DeFileItem[];
  compact?: boolean;
  align?: 'start' | 'end';
}>();

const imageFiles = computed(() => props.files.filter(isImageFile));
const otherFiles = computed(() => props.files.filter((file) => !isImageFile(file)));
</script>

<template>
  <div
    v-if="files.length"
    class="message-file-attachments"
    :class="{
      'message-file-attachments--compact': compact,
      'message-file-attachments--end': align === 'end'
    }"
  >
    <MessageFileImagePreview
      v-for="file in imageFiles"
      :key="file.id"
      :event-id="eventId"
      :file="file"
      :compact="compact"
    />
    <SendFileCard
      v-if="otherFiles.length"
      :event-id="eventId"
      :files="otherFiles"
      :compact="compact"
    />
  </div>
</template>

<style scoped lang="scss">
.message-file-attachments {
  display: grid;
  gap: var(--de-space-2);
  margin-top: var(--de-space-3);
  width: 100%;
}

.message-file-attachments--end {
  justify-items: end;
}

.message-file-attachments--compact {
  margin-top: 0;
}
</style>
