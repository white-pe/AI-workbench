<script setup lang="ts">
import type { DeMember } from '@/types/workbench';

withDefaults(
  defineProps<{
    members: DeMember[];
    layout?: 'chip' | 'grid';
  }>(),
  {
    layout: 'grid'
  }
);
</script>

<template>
  <ul v-if="layout === 'grid'" class="member-grid">
    <li v-for="m in members" :key="m.id" class="member-card" :title="m.name">
      <div class="avatar-wrap">
        <span class="avatar">{{ m.name.slice(0, 1) }}</span>
        <span v-if="m.online" class="online" aria-label="在线" />
      </div>
      <span class="member-name">{{ m.name }}</span>
      <span class="member-role">{{ m.role }}</span>
    </li>
  </ul>

  <ul v-else class="member-list">
    <li v-for="m in members" :key="m.id" class="member-chip" :title="m.name">
      <span class="avatar">{{ m.name.slice(0, 1) }}</span>
      <span class="member-name">{{ m.name }}</span>
      <span v-if="m.online" class="online-dot" aria-hidden="true" />
    </li>
  </ul>
</template>

<style scoped lang="scss">
.member-grid {
  list-style: none;
  margin: 0;
  padding: 4px 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(72px, 1fr));
  gap: 12px 8px;
}

.member-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  min-width: 0;
}

.avatar-wrap {
  position: relative;
  flex-shrink: 0;
}

.avatar {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, var(--color-primary-soft), var(--color-bg-elevated));
  border: 1px solid var(--color-primary-border);
  color: var(--color-primary);
  font-weight: 700;
  font-size: 16px;
}

.online {
  position: absolute;
  right: 1px;
  bottom: 1px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--color-success);
  border: 2px solid var(--color-bg-elevated);
}

.member-name {
  width: 100%;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.member-role {
  width: 100%;
  font-size: 11px;
  color: var(--color-text-muted);
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.member-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.member-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: var(--radius-lg);
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
  transition: box-shadow var(--de-transition-base);

  &:hover {
    box-shadow: var(--shadow-sm);
  }
  min-width: 0;

  .avatar {
    width: 28px;
    height: 28px;
    font-size: 13px;
  }

  .member-name {
    font-size: 13px;
    text-align: left;
  }
}

.online-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-success);
  flex-shrink: 0;
}
</style>
