<script setup lang="ts">
import type { DeAgentRunStatus } from '@/types/dashboard';
import type { DeManagerCatalogItem } from '@/types/workbench';

defineProps<{
  managers: DeManagerCatalogItem[];
  selectedId: string;
}>();

const emit = defineEmits<{
  select: [id: string];
}>();

function statusClass(status: DeAgentRunStatus) {
  return `status-${status}`;
}

function getInitial(name: string) {
  const trimmed = name.trim();
  return trimmed.length ? trimmed.slice(0, 1) : '?';
}
</script>

<template>
  <div class="manager-grid">
    <button
      v-for="manager in managers"
      :key="manager.id"
      type="button"
      class="manager-card"
      :class="{
        selected: selectedId === manager.id,
        disabled: !manager.selectable
      }"
      :disabled="!manager.selectable"
      @click="emit('select', manager.id)"
    >
      <span v-if="selectedId === manager.id" class="check-badge" aria-hidden="true">✓</span>
      <span class="manager-avatar" aria-hidden="true">{{ getInitial(manager.name) }}</span>
      <span class="manager-name">{{ manager.name }}</span>
      <span class="manager-role">{{ manager.role }}</span>
      <span v-if="manager.description" class="manager-description">{{ manager.description }}</span>
      <span class="manager-status">
        <span class="status-dot" :class="statusClass(manager.status)" />
        {{ manager.statusLabel }}
      </span>
    </button>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.manager-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 12px;
  flex-shrink: 0;
}

.manager-card {
  @include surface-card(16px);
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  cursor: pointer;
  text-align: left;
  @include interactive-lift;

  &:hover:not(:disabled) {
    border-color: var(--color-primary-border);
  }

  &.selected {
    border-color: var(--color-primary);
    background: var(--color-primary-soft);
    box-shadow: var(--de-focus-ring);
  }

  &.disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }
}

.check-badge {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--color-primary);
  color: var(--color-bg-elevated);
  font-size: 12px;
  line-height: 20px;
  font-weight: 700;
  text-align: center;
}

.manager-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 600;
  color: var(--color-primary);
  background: var(--color-primary-soft);
  border: 1px solid var(--color-primary-border);
}

.manager-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}

.manager-role,
.manager-description {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.manager-description {
  line-height: 17px;
}

.manager-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--color-text-muted);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;

  &.status-running {
    background: var(--color-primary);
  }

  &.status-online {
    background: var(--color-success);
  }

  &.status-idle {
    background: var(--de-warning);
  }

  &.status-offline {
    background: var(--color-text-muted);
  }
}
</style>
