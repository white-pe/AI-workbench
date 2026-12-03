<script setup lang="ts">
import { computed } from 'vue';
import { ChatDotRound, Grid } from '@element-plus/icons-vue';
import { useWorkbenchUiStore } from '@/store/workbenchUi';

const ui = useWorkbenchUiStore();

const mode = computed(() => ui.workbenchMode);

function pickMode(next: 'dialog' | 'space') {
  ui.setWorkbenchMode(next);
}
</script>

<template>
  <div class="mode-switch" role="tablist" aria-label="视图切换">
    <button
      type="button"
      class="mode-switch__btn"
      :class="{ active: mode === 'dialog' }"
      role="tab"
      :aria-selected="mode === 'dialog'"
      @click="pickMode('dialog')"
    >
      <el-icon class="mode-switch__icon"><ChatDotRound /></el-icon>
      <span>会话</span>
    </button>
    <button
      type="button"
      class="mode-switch__btn"
      :class="{ active: mode === 'space' }"
      role="tab"
      :aria-selected="mode === 'space'"
      @click="pickMode('space')"
    >
      <el-icon class="mode-switch__icon"><Grid /></el-icon>
      <span>空间</span>
    </button>
  </div>
</template>

<style scoped lang="scss">
.mode-switch {
  display: inline-flex;
  flex-shrink: 0;
  gap: 2px;
  padding: 3px;
  border-radius: var(--radius-pill);
  background: var(--color-surface-2);
  border: 1px solid var(--color-border);
}

.mode-switch__btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border: none;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--color-text-secondary);
  font-size: var(--de-font-sm);
  font-weight: 600;
  cursor: pointer;
  transition:
    background var(--de-transition-base),
    color var(--de-transition-base),
    box-shadow var(--de-transition-base);

  &:hover:not(.active) {
    color: var(--color-text);
    background: var(--color-bg-elevated);
  }

  &.active {
    background: var(--color-bg-elevated);
    color: var(--color-primary);
    border: 1px solid var(--color-primary-border);
    box-shadow: var(--shadow-sm), var(--shadow-inset);
  }
}

.mode-switch__icon {
  font-size: 15px;
}
</style>
