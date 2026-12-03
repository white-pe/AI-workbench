<script setup lang="ts">
import type { DeAgentCatalogItem } from '@/types/workbench';
import type { DeAgentRunStatus } from '@/types/dashboard';

defineProps<{
  agents: DeAgentCatalogItem[];
  selectedIds: string[];
}>();

const emit = defineEmits<{
  toggle: [id: string];
}>();

function statusClass(status: DeAgentRunStatus) {
  return `status-${status}`;
}

function isSelected(selectedIds: string[], id: string) {
  return selectedIds.includes(id);
}

function getInitial(name: string) {
  const trimmed = name.trim();
  return trimmed.length ? trimmed.slice(0, 1) : '?';
}
</script>

<template>
  <div class="agent-grid-wrap">
    <div class="agent-grid">
      <button
        v-for="agent in agents"
        :key="agent.id"
        type="button"
        class="agent-card"
        :class="{
          selected: isSelected(selectedIds, agent.id),
          disabled: !agent.selectable
        }"
        :disabled="!agent.selectable"
        @click="emit('toggle', agent.id)"
      >
        <span v-if="isSelected(selectedIds, agent.id)" class="check-badge" aria-hidden="true">✓</span>
        <span class="agent-avatar" aria-hidden="true">{{ getInitial(agent.name) }}</span>
        <span class="agent-name">{{ agent.name }}</span>
        <span class="agent-role">{{ agent.role }}</span>
        <span class="agent-description">{{ agent.description || '\u00a0' }}</span>
        <span class="agent-status">
          <span class="status-dot" :class="statusClass(agent.status)" />
          {{ agent.statusLabel }}
        </span>
      </button>
    </div>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.agent-grid-wrap {
  min-height: 0;
}

.agent-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(148px, 1fr));
  gap: 12px;
}

.agent-card {
  @include surface-card(16px 12px);
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  height: 172px;
  width: 100%;
  box-sizing: border-box;
  overflow: hidden;
  cursor: pointer;
  text-align: center;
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
}

.agent-avatar {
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

.agent-name,
.agent-role {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.agent-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}

.agent-role {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.agent-description {
  flex: 1;
  min-height: 34px;
  max-height: 34px;
  width: 100%;
  overflow: hidden;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  font-size: 12px;
  line-height: 17px;
  color: var(--color-text-secondary);
}

.agent-status {
  flex-shrink: 0;
  margin-top: auto;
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
