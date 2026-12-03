<script setup lang="ts">
import { Files, Loading } from '@element-plus/icons-vue';
import type { SendFilePendingItem } from '@/utils/workbenchDisplay';

defineProps<{
  items: SendFilePendingItem[];
  compact?: boolean;
}>();
</script>

<template>
  <ul
    v-if="items.length"
    class="send-file-loading"
    :class="{ 'send-file-loading--compact': compact }"
  >
    <li v-for="item in items" :key="item.key" class="send-file-loading-card">
      <span class="send-file-loading-icon" aria-hidden="true">
        <el-icon v-if="item.status === 'loading'" class="is-loading">
          <Loading />
        </el-icon>
        <el-icon v-else>
          <Files />
        </el-icon>
      </span>
      <div class="send-file-loading-meta">
        <span class="send-file-loading-name">{{ item.name }}</span>
        <span
          class="send-file-loading-status"
          :class="{ 'send-file-loading-status--failed': item.status === 'failed' }"
        >
          {{ item.status === 'failed' ? '加载失败' : '加载中…' }}
        </span>
      </div>
    </li>
  </ul>
</template>

<style scoped lang="scss">
.send-file-loading--compact {
  margin: 0;
}

.send-file-loading {
  list-style: none;
  margin: var(--space-3) 0 0;
  padding: 0;
  display: grid;
  gap: var(--space-2);
}

.send-file-loading-card {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border: 1px dashed var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-1);
}

.send-file-loading-icon {
  display: grid;
  place-items: center;
  width: 24px;
  height: 28px;
  flex-shrink: 0;
  border-radius: var(--radius-sm);
  background: var(--color-surface-2);
  color: var(--color-text-muted);
  font-size: 14px;
}

.send-file-loading-meta {
  min-width: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.send-file-loading-name {
  font-size: var(--de-font-base);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.send-file-loading-status {
  font-size: var(--de-font-sm);
  color: var(--color-text-muted);
}

.send-file-loading-status--failed {
  color: var(--color-danger);
}
</style>
