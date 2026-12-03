<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue';
import { Download } from '@element-plus/icons-vue';
import { ElMessage } from 'element-plus';
import * as filesApi from '@/api/files';
import { ApiError } from '@/api/client';
import FileTypeIcon from '@/components/shared/FileTypeIcon.vue';
import MarkdownContent from '@/components/shared/MarkdownContent.vue';
import type { DeFileItem } from '@/types/workbench';
import { isTextPreviewable } from '@/utils/fileVisual';
import { fileSourceLabel, formatSidebarTime } from '@/utils/workbenchDisplay';

const props = withDefaults(
  defineProps<{
    eventId: string;
    files: DeFileItem[];
    layout?: 'card' | 'table';
  }>(),
  {
    layout: 'card'
  }
);

const previewVisible = ref(false);
const previewTitle = ref('');
const previewMode = ref<'text' | 'pdf'>('text');
const previewText = ref('');
const previewPdfUrl = ref('');
const downloadingId = ref<string | null>(null);

function canPreview(file: DeFileItem): boolean {
  return file.ext === 'pdf' || isTextPreviewable(file);
}

async function onPreview(file: DeFileItem) {
  if (!canPreview(file)) {
    ElMessage.info(`暂不支持在线预览「${file.name}」，请下载后查看`);
    return;
  }

  cleanupPreviewUrl();
  previewTitle.value = file.name;
  previewText.value = '';
  previewPdfUrl.value = '';

  try {
    if (file.ext === 'pdf') {
      previewMode.value = 'pdf';
      previewPdfUrl.value = await filesApi.previewPdfFile(props.eventId, file.id);
    } else {
      previewMode.value = 'text';
      const preview = await filesApi.previewTextFile(props.eventId, file.id);
      previewText.value = preview.content;
    }
    previewVisible.value = true;
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '预览失败';
    ElMessage.error(msg);
  }
}

function cleanupPreviewUrl() {
  if (previewPdfUrl.value) {
    URL.revokeObjectURL(previewPdfUrl.value);
    previewPdfUrl.value = '';
  }
}

function onPreviewClosed() {
  cleanupPreviewUrl();
  previewText.value = '';
}

onBeforeUnmount(cleanupPreviewUrl);

async function onDownload(file: DeFileItem) {
  if (downloadingId.value === file.id) return;

  downloadingId.value = file.id;
  try {
    await filesApi.downloadFile(props.eventId, file);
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
  <p v-if="!props.files.length" class="file-empty">暂无文件</p>

  <ul v-else-if="layout === 'table'" class="file-table">
    <li
      v-for="f in props.files"
      :key="f.id"
      class="file-table-row"
      :title="f.name"
      @click="onPreview(f)"
    >
      <FileTypeIcon :file="f" :event-id="props.eventId" size="sm" />
      <span class="file-name">{{ f.name }}</span>
      <span class="file-who" :title="f.who">{{ f.who }}</span>
      <span class="file-when">{{ formatSidebarTime(f.when) }}</span>
      <span class="file-size">{{ f.size }}</span>
      <el-button
        class="file-download-btn"
        type="primary"
        link
        :icon="Download"
        :loading="downloadingId === f.id"
        :disabled="downloadingId !== null && downloadingId !== f.id"
        title="下载"
        aria-label="下载"
        @click.stop="onDownload(f)"
      />
    </li>
  </ul>

  <ul v-else class="file-list">
    <li v-for="f in props.files" :key="f.id" class="file-row">
      <FileTypeIcon :file="f" :event-id="props.eventId" size="md" />
      <div class="file-body">
        <div class="file-name-row">
          <span class="file-name">{{ f.name }}</span>
          <span v-if="f.source" class="file-source">{{ fileSourceLabel(f.source) }}</span>
        </div>
        <div v-if="f.description" class="file-desc">{{ f.description }}</div>
        <div class="file-meta">{{ f.who }} · {{ f.when }} · {{ f.size }}</div>
        <div class="file-actions">
          <button type="button" class="link" @click.stop="onPreview(f)">预览</button>
          <button
            type="button"
            class="link"
            :disabled="downloadingId !== null"
            @click.stop="onDownload(f)"
          >
            {{ downloadingId === f.id ? '下载中…' : '下载' }}
          </button>
        </div>
      </div>
    </li>
  </ul>

  <el-dialog
    v-model="previewVisible"
    :title="previewTitle"
    width="760px"
    class="file-preview-dialog"
    append-to-body
    align-center
    destroy-on-close
    @closed="onPreviewClosed"
  >
    <MarkdownContent
      v-if="previewMode === 'text'"
      :source="previewText"
      class="text-preview msg-summary--markdown"
    />
    <iframe
      v-else
      class="pdf-preview"
      :src="previewPdfUrl"
      title="PDF 文件预览"
    />
  </el-dialog>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.file-empty {
  margin: 0;
  padding: var(--space-2) var(--space-1);
  font-size: 12px;
  color: var(--color-text-muted);
  text-align: center;
}

.file-table {
  list-style: none;
  margin: 0;
  padding: 0;
}

.file-table-row {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) auto auto auto 28px;
  gap: var(--space-2);
  align-items: center;
  min-height: 36px;
  padding: var(--space-1) var(--space-1);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: background var(--transition-fast);

  &:hover {
    background: var(--color-surface-2);
  }

  .file-name {
    font-size: 12px;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
  }

  .file-who {
    font-size: 11px;
    color: var(--color-text-secondary);
    white-space: nowrap;
    max-width: 72px;
    overflow: hidden;
    text-overflow: ellipsis;

    @media (max-width: 1279px) {
      display: none;
    }
  }

  .file-when {
    font-size: 11px;
    color: var(--color-text-muted);
    white-space: nowrap;
  }

  .file-size {
    font-size: 11px;
    color: var(--color-text-muted);
    text-align: right;
    white-space: nowrap;
  }

  .file-download-btn {
    justify-self: center;
    padding: 0;
    min-height: auto;
    color: var(--color-primary);

    &:hover {
      color: var(--color-primary);
    }
  }
}

.file-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.file-row {
  display: flex;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-bg-elevated);
  transition:
    border-color var(--transition-base),
    box-shadow var(--transition-base),
    background var(--transition-base);

  &:hover {
    border-color: var(--color-primary-border);
    background: var(--color-surface-1);
    box-shadow: var(--shadow-sm);
  }
}

.file-body {
  min-width: 0;
  flex: 1;
}

.file-name-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.file-name {
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
  flex: 1;
}

.file-source {
  flex-shrink: 0;
  font-size: 10px;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 999px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
}

.file-desc {
  margin-top: 4px;
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.4;
}

.file-meta {
  font-size: 11px;
  color: var(--color-text-muted);
  margin-top: 4px;
}

.file-actions {
  margin-top: 6px;
  display: flex;
  gap: 12px;
}

.link {
  border: none;
  background: none;
  padding: 0;
  font-size: 12px;
  color: var(--color-primary);
  cursor: pointer;

  &:hover {
    text-decoration: underline;
  }
}

.text-preview {
  min-height: 360px;
  max-height: 560px;
  overflow: auto;
  @include scroll-panel;
  margin: 0;
  padding: 14px;
  border-radius: var(--radius-md);
  background: var(--color-bg-page);
  color: var(--color-text);
  white-space: normal;
}

.pdf-preview {
  width: 100%;
  height: 620px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-bg-page);
}
</style>
