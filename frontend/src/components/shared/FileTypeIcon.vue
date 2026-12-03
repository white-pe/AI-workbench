<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import {
  DataLine,
  Document,
  DocumentCopy,
  Files,
  FolderOpened,
  Loading,
  Notebook,
  Picture
} from '@element-plus/icons-vue';
import type { Component } from 'vue';
import type { DeFileItem } from '@/types/workbench';
import { resolveFileAccessUrl } from '@/utils/fileAccess';
import { resolveFileVisual, type FileVisualKind } from '@/utils/fileVisual';

const props = withDefaults(
  defineProps<{
    file: DeFileItem;
    eventId?: string;
    size?: 'sm' | 'md';
  }>(),
  {
    size: 'sm'
  }
);

const visual = computed(() => resolveFileVisual(props.file));

const ICON_BY_KIND: Record<Exclude<FileVisualKind, 'image'>, Component> = {
  pdf: Document,
  word: Document,
  excel: DataLine,
  ppt: Notebook,
  text: Document,
  code: DocumentCopy,
  archive: FolderOpened,
  unknown: Files
};

const iconComponent = computed(() => {
  if (visual.value.kind === 'image') return Picture;
  return ICON_BY_KIND[visual.value.kind];
});

const thumbnailUrl = ref<string | undefined>();
const thumbnailLoading = ref(false);
const thumbnailFailed = ref(false);
let loadGeneration = 0;

function loadThumbnail() {
  if (!visual.value.showThumbnail || !props.eventId) return;

  const generation = ++loadGeneration;
  thumbnailUrl.value = undefined;
  thumbnailFailed.value = false;
  thumbnailLoading.value = true;

  try {
    const url = resolveFileAccessUrl(props.eventId, props.file);
    if (generation !== loadGeneration) return;
    thumbnailUrl.value = url;
  } catch {
    if (generation === loadGeneration) thumbnailFailed.value = true;
  } finally {
    if (generation === loadGeneration) thumbnailLoading.value = false;
  }
}

watch(
  () => `${props.eventId ?? ''}:${props.file.id}:${visual.value.showThumbnail}`,
  () => void loadThumbnail(),
  { immediate: true }
);

onBeforeUnmount(() => {
  loadGeneration += 1;
});

const ariaLabel = computed(() => `${props.file.name}（${visual.value.label}）`);
</script>

<template>
  <span
    class="file-type-icon"
    :class="[
      `file-type-icon--${visual.kind}`,
      `file-type-icon--tone-${visual.tone}`,
      `file-type-icon--${size}`
    ]"
    :aria-label="ariaLabel"
    :title="ariaLabel"
  >
    <img
      v-if="visual.showThumbnail && thumbnailUrl"
      class="file-type-icon__thumb"
      :src="thumbnailUrl"
      :alt="file.name"
      loading="lazy"
      @error="thumbnailFailed = true"
    />
    <el-icon v-else-if="visual.showThumbnail && thumbnailLoading" class="is-loading">
      <Loading />
    </el-icon>
    <el-icon v-else>
      <component :is="iconComponent" />
    </el-icon>
  </span>
</template>

<style scoped lang="scss">
.file-type-icon {
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border-radius: var(--radius-sm);
  color: var(--color-bg-elevated);
  overflow: hidden;

  &--sm {
    width: 24px;
    height: 28px;
    font-size: 14px;
  }

  &--md {
    width: 28px;
    height: 32px;
    font-size: 16px;
  }

  &--tone-primary {
    background: var(--color-primary);
  }

  &--tone-danger {
    background: var(--color-danger);
  }

  &--tone-success {
    background: var(--color-success);
  }

  &--tone-warning {
    background: var(--color-warning);
  }

  &--tone-info {
    background: var(--color-info);
  }

  &--tone-muted {
    background: var(--color-text-muted);
  }

  &--image {
    background: var(--color-surface-2);
    color: var(--color-text-muted);
    border: 1px solid var(--color-border);
  }
}

.file-type-icon__thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
</style>
