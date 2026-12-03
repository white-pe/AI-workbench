<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue';
import { ElMessage } from 'element-plus';
import { FullScreen, Loading, Picture } from '@element-plus/icons-vue';
import type { DeFileItem } from '@/types/workbench';
import { ApiError } from '@/api/client';
import * as filesApi from '@/api/files';
import { resolveFileAccessUrl } from '@/utils/fileAccess';

const props = defineProps<{
  eventId: string;
  file: DeFileItem;
  compact?: boolean;
}>();

const imageUrl = ref<string | undefined>();
const loading = ref(false);
const failed = ref(false);
const dialogVisible = ref(false);
const downloading = ref(false);
let loadGeneration = 0;

async function loadPreview() {
  const generation = ++loadGeneration;
  imageUrl.value = undefined;
  failed.value = false;
  loading.value = true;
  try {
    const url = resolveFileAccessUrl(props.eventId, props.file);
    if (generation !== loadGeneration) return;
    imageUrl.value = url;
  } catch {
    if (generation === loadGeneration) failed.value = true;
  } finally {
    if (generation === loadGeneration) loading.value = false;
  }
}

async function onDownload() {
  if (downloading.value) return;
  downloading.value = true;
  try {
    await filesApi.downloadFile(props.eventId, props.file);
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '下载失败';
    ElMessage.error(msg);
  } finally {
    downloading.value = false;
  }
}

watch(
  () => `${props.eventId}:${props.file.id}`,
  () => void loadPreview(),
  { immediate: true }
);

onBeforeUnmount(() => {
  loadGeneration += 1;
});
</script>

<template>
  <div class="msg-file-image" :class="{ 'msg-file-image--compact': compact }">
    <button
      type="button"
      class="msg-file-image__viewer"
      :disabled="!imageUrl && !loading"
      :aria-label="`查看图片：${file.name}`"
      @click="dialogVisible = true"
    >
      <img v-if="imageUrl" :src="imageUrl" :alt="file.name" />
      <span v-else class="msg-file-image__placeholder">
        <el-icon :class="{ 'is-loading': loading }">
          <Loading v-if="loading" />
          <Picture v-else />
        </el-icon>
        {{ failed ? '图片加载失败' : '图片加载中…' }}
      </span>
      <span class="msg-file-image__caption">
        <strong>{{ file.name }}</strong>
        <el-icon><FullScreen /></el-icon>
      </span>
    </button>
    <div class="msg-file-image__actions">
      <span v-if="file.size" class="msg-file-image__size">{{ file.size }}</span>
      <button
        type="button"
        class="msg-file-image__download"
        :disabled="downloading"
        @click.stop="onDownload"
      >
        {{ downloading ? '下载中…' : '下载' }}
      </button>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="file.name"
      width="min(1120px, 92vw)"
      append-to-body
      align-center
      destroy-on-close
    >
      <img
        v-if="imageUrl"
        class="msg-file-image__dialog-image"
        :src="imageUrl"
        :alt="file.name"
      />
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.msg-file-image {
  display: grid;
  gap: var(--de-space-2);
}

.msg-file-image__viewer {
  position: relative;
  display: block;
  width: 100%;
  max-width: 360px;
  padding: 0;
  border: 1px solid var(--de-border, var(--color-border));
  border-radius: var(--de-radius-md, 8px);
  background: var(--de-surface-1, var(--color-surface-muted));
  overflow: hidden;
  cursor: zoom-in;

  img {
    display: block;
    width: 100%;
    max-height: 240px;
    object-fit: contain;
    background: #fff;
  }
}

.msg-file-image--compact .msg-file-image__viewer {
  max-width: 100%;
}

.msg-file-image__placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 120px;
  color: var(--de-text-secondary, var(--color-text-muted));
  font-size: var(--de-font-sm);
}

.msg-file-image__caption {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  font-size: var(--de-font-sm);
  color: var(--de-text-secondary, var(--color-text-muted));

  strong {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--de-text, var(--color-text));
    font-weight: 500;
  }
}

.msg-file-image__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--de-space-2);
}

.msg-file-image__size {
  font-size: var(--de-font-sm);
  color: var(--de-text-secondary, var(--color-text-muted));
}

.msg-file-image__download {
  border: 1px solid var(--de-primary-border, rgba(31, 111, 255, 0.35));
  background: var(--de-primary-soft, rgba(31, 111, 255, 0.08));
  color: var(--de-primary, #1f6fff);
  border-radius: var(--de-radius-pill, 999px);
  padding: 4px 12px;
  font-size: var(--de-font-sm);
  cursor: pointer;

  &:hover:not(:disabled) {
    background: var(--de-primary, #1f6fff);
    color: #fff;
  }

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
}

.msg-file-image__dialog-image {
  display: block;
  width: 100%;
  max-height: 80vh;
  object-fit: contain;
}
</style>
