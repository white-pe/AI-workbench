<script setup lang="ts">
import { nextTick, ref, watch } from 'vue';
import type { DeMember } from '@/types/workbench';
import {
  memberIdentityKind,
  memberIdentityLabel,
  mentionBlockReasonLabel
} from '@/utils/mentionTargets';

const props = withDefaults(
  defineProps<{
    members: DeMember[];
    highlightIndex?: number;
    emptyText?: string;
  }>(),
  {
    highlightIndex: -1,
    emptyText: '无匹配成员'
  }
);

const emit = defineEmits<{
  pick: [member: DeMember];
}>();

const itemRefs = ref<(HTMLButtonElement | null)[]>([]);

function setItemRef(el: HTMLButtonElement | null, index: number) {
  itemRefs.value[index] = el;
}

function onPick(member: DeMember) {
  if (member.mentionable === false) return;
  emit('pick', member);
}

watch(
  () => props.highlightIndex,
  (index) => {
    if (index < 0) return;
    void nextTick(() => {
      itemRefs.value[index]?.scrollIntoView({ block: 'nearest' });
    });
  }
);
</script>

<template>
  <ul class="mention-picker">
    <li v-for="(member, index) in members" :key="member.id">
      <button
        :ref="(el) => setItemRef(el as HTMLButtonElement | null, index)"
        type="button"
        class="mention-picker__item"
        :class="{
          'mention-picker__item--disabled': member.mentionable === false,
          'mention-picker__item--active': index === highlightIndex
        }"
        :disabled="member.mentionable === false"
        :aria-selected="index === highlightIndex"
        @click="onPick(member)"
      >
        <span
          class="mention-picker__avatar"
          :class="`mention-picker__avatar--${memberIdentityKind(member)}`"
        >
          {{ member.name.slice(0, 1) }}
        </span>
        <span class="mention-picker__name">{{ member.name }}</span>
        <span class="mention-picker__identity">{{ memberIdentityLabel(member) }}</span>
        <span
          v-if="member.mentionable === false && member.mentionBlockReason"
          class="mention-picker__status"
        >
          {{ mentionBlockReasonLabel(member.mentionBlockReason) }}
        </span>
      </button>
    </li>
    <li v-if="!members.length" class="mention-picker__empty">{{ emptyText }}</li>
  </ul>
</template>

<style scoped lang="scss">
.mention-picker {
  list-style: none;
  margin: 0;
  padding: 4px;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.mention-picker__item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-height: 32px;
  padding: 4px 8px;
  border: none;
  border-radius: var(--radius-sm, 6px);
  background: transparent;
  cursor: pointer;
  text-align: left;

  &:hover:not(:disabled),
  &--active:not(:disabled) {
    background: var(--color-surface-muted, #f4f6f8);
  }

  &--disabled,
  &:disabled {
    cursor: not-allowed;
    opacity: 0.55;
  }
}

.mention-picker__avatar {
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  border: 1px solid var(--color-primary-border, #bfd7ff);
  background: var(--color-primary-soft, #eef4ff);
  color: var(--de-primary, #1f6fff);

  &--manager {
    background: linear-gradient(145deg, #eef4ff, #f8fafc);
  }

  &--worker {
    background: var(--color-bg-muted, #f1f5f9);
    border-color: var(--color-border, #e2e8f0);
    color: var(--color-text-secondary, #64748b);
  }

  &--collaborator {
    background: var(--color-primary-soft, #eef4ff);
  }
}

.mention-picker__name {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--color-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mention-picker__identity {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--color-text-tertiary, #94a3b8);
}

.mention-picker__status {
  flex-shrink: 0;
  font-size: 10px;
  color: var(--color-text-tertiary, #94a3b8);
}

.mention-picker__empty {
  padding: 10px 8px;
  font-size: 12px;
  color: var(--color-text-secondary);
  text-align: center;
}
</style>
