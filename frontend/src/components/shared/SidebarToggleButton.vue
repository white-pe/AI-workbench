<script setup lang="ts">
import { Expand, Fold } from '@element-plus/icons-vue';
import { useWorkbenchUiStore } from '@/store/workbenchUi';

const props = defineProps<{
  mode: 'collapse' | 'expand';
}>();

const ui = useWorkbenchUiStore();

const label = props.mode === 'collapse' ? '收起侧栏' : '展开侧栏';
const ToggleIcon = props.mode === 'collapse' ? Fold : Expand;
</script>

<template>
  <button
    type="button"
    class="sidebar-toggle-btn"
    :title="label"
    :aria-label="label"
    @click="ui.toggleSidebar"
  >
    <el-icon class="toggle-icon"><component :is="ToggleIcon" /></el-icon>
  </button>
</template>

<style scoped lang="scss">
.sidebar-toggle-btn {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text);
  cursor: pointer;
  display: grid;
  place-items: center;

  &:hover {
    background: var(--color-primary-soft);
    color: var(--color-primary);
  }
}

.toggle-icon {
  font-size: 18px;
}
</style>
