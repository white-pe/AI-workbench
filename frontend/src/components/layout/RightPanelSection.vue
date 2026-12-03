<script setup lang="ts">
import { ref } from 'vue';
import { ArrowRight } from '@element-plus/icons-vue';
import { useScrollBoundaryLock } from '@/utils/useScrollBoundaryLock';

const props = withDefaults(
  defineProps<{
    title: string;
    collapsed?: boolean;
    tone?: 'default' | 'alt';
  }>(),
  {
    collapsed: false,
    tone: 'default'
  }
);

const emit = defineEmits<{
  'update:collapsed': [value: boolean];
}>();

function toggle() {
  emit('update:collapsed', !props.collapsed);
}

const bodyRef = ref<HTMLElement | null>(null);
useScrollBoundaryLock(bodyRef);
</script>

<template>
  <section
    class="rp-section"
    :class="{ 'is-collapsed': collapsed, 'rp-section--alt': tone === 'alt' }"
  >
    <button
      type="button"
      class="rp-section__header"
      :aria-expanded="!collapsed"
      @click="toggle"
    >
      <el-icon class="rp-section__chevron" :class="{ 'is-collapsed': collapsed }">
        <ArrowRight />
      </el-icon>
      <span class="rp-section__title">{{ title }}</span>
    </button>

    <template v-if="!collapsed">
      <div ref="bodyRef" class="rp-section__body">
        <slot />
      </div>
      <div v-if="$slots.footer" class="rp-section__footer">
        <slot name="footer" />
      </div>
    </template>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.rp-section {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--color-bg-elevated);
  overflow: hidden;
  border-bottom: 1px solid var(--color-border);

  &--alt {
    background: var(--color-surface-1);
  }

  &:last-child {
    border-bottom: none;
  }

  &.is-collapsed {
    height: auto;
  }
}

.rp-section__header {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  flex-shrink: 0;
  margin: 0;
  padding: 9px 12px;
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
  color: var(--color-text);
  transition: background var(--de-transition-fast);

  &:hover {
    background: var(--color-surface-2);
  }
}

.rp-section__chevron {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--color-text-muted);
  transition: transform var(--de-transition-base);
  transform: rotate(90deg);

  &.is-collapsed {
    transform: rotate(0deg);
  }

  @media (prefers-reduced-motion: reduce) {
    transition: none;
  }
}

.rp-section__title {
  font-family: var(--font-display);
  font-size: var(--de-font-sm);
  font-weight: 600;
  letter-spacing: 0.01em;
  color: var(--color-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rp-section__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  @include scroll-panel;
  padding: 0 12px 10px;
}

.rp-section__footer {
  flex-shrink: 0;
  padding: 0 12px 10px;
}
</style>
