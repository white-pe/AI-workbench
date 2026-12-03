<script setup lang="ts">
import { ref } from 'vue';
import { ElMessage } from 'element-plus';
import type { DeFileItem } from '@/types/workbench';
import * as filesApi from '@/api/files';
import { ApiError } from '@/api/client';
import FileTypeIcon from '@/components/shared/FileTypeIcon.vue';

defineProps<{
  eventId: string;
  files: DeFileItem[];
  compact?: boolean;
}>();

const downloadingId = ref<string | null>(null);

async function onDownload(eventId: string, file: DeFileItem) {
  if (downloadingId.value === file.id) return;
  downloadingId.value = file.id;
  try {
    await filesApi.downloadFile(eventId, file);
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '下载失败';
    ElMessage.error(msg);
  } finally {
    if (downloadingId.value === file.id) {
      downloadingId.value = null;
    }
  }
}
</script>

<template>
  <ul v-if="files.length" class="send-file-cards" :class="{ 'send-file-cards--compact': compact }">
    <li v-for="file in files" :key="file.id" class="send-file-card">
      <FileTypeIcon :file="file" :event-id="eventId" size="sm" class="send-file-card-icon" />
      <div class="send-file-card-meta">
        <span class="send-file-card-name">{{ file.name }}</span>
        <span v-if="file.size" class="send-file-card-size">{{ file.size }}</span>
      </div>
      <button
        type="button"
        class="send-file-card-btn"
        :disabled="downloadingId !== null && downloadingId !== file.id"
        @click="onDownload(eventId, file)"
      >
        {{ downloadingId === file.id ? '下载中…' : '下载' }}
      </button>
    </li>
  </ul>
</template>

<style scoped lang="scss">
.send-file-cards--compact {
  margin: 0;
}

.send-file-cards {
  list-style: none;
  margin: var(--space-3) 0 0;
  padding: 0;
  display: grid;
  gap: var(--space-2);
}

.send-file-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-1);
  transition:
    border-color var(--transition-base),
    background var(--transition-base);

  &:hover {
    border-color: var(--color-primary-border);
    background: var(--color-surface-0);
  }
}

.send-file-card-icon {
  flex-shrink: 0;
}

.send-file-card-meta {
  min-width: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.send-file-card-name {
  font-size: var(--de-font-base);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.send-file-card-size {
  font-size: var(--de-font-sm);
  color: var(--color-text-muted);
}

.send-file-card-btn {
  flex-shrink: 0;
  border: 1px solid var(--color-primary-border);
  background: var(--color-primary-soft);
  color: var(--color-primary);
  border-radius: var(--radius-pill);
  padding: 4px 12px;
  font-size: var(--de-font-sm);
  cursor: pointer;
  transition:
    background var(--transition-base),
    color var(--transition-base);

  &:hover:not(:disabled) {
    background: var(--color-primary);
    color: var(--color-surface-0);
  }

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
}
</style>
