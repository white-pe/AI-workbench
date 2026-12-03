<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import type { DeMember } from '@/types/workbench';
import type { CaretCoordinates } from '@/utils/textareaCaret';
import MentionMemberPicker from '@/components/workbench/MentionMemberPicker.vue';

const props = defineProps<{
  open: boolean;
  coords: CaretCoordinates;
  members: DeMember[];
  highlightIndex: number;
  textareaEl: HTMLTextAreaElement | null;
}>();

const emit = defineEmits<{
  pick: [member: DeMember];
  close: [];
}>();

const panelRef = ref<HTMLElement | null>(null);

const style = computed(() => {
  const gap = 4;
  const panelWidth = 216;
  const panelMaxHeight = 180;
  const viewportW = window.innerWidth;
  const viewportH = window.innerHeight;

  const caretBottom = props.coords.top + props.coords.height;
  let top = caretBottom + gap;
  let left = props.coords.left;
  let transform: string | undefined;

  const spaceBelow = viewportH - top;
  const flipThreshold = 96;
  if (spaceBelow < flipThreshold && props.coords.top > flipThreshold + gap) {
    top = props.coords.top - gap;
    transform = 'translateY(-100%)';
  }

  if (left + panelWidth > viewportW - 8) {
    left = Math.max(8, viewportW - panelWidth - 8);
  }
  if (left < 8) left = 8;

  return {
    top: `${top}px`,
    left: `${left}px`,
    width: `${panelWidth}px`,
    maxHeight: `${panelMaxHeight}px`,
    transform
  };
});

function onDocumentPointerDown(e: PointerEvent) {
  if (!props.open) return;
  const target = e.target as Node | null;
  if (!target) return;
  if (panelRef.value?.contains(target)) return;
  if (props.textareaEl?.contains(target)) return;
  emit('close');
}

onMounted(() => {
  document.addEventListener('pointerdown', onDocumentPointerDown, true);
});

onUnmounted(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown, true);
});
</script>

<template>
  <Teleport to="body">
    <div
      v-show="open"
      ref="panelRef"
      class="composer-mention-popover"
      role="listbox"
      aria-label="选择要 @ 的成员"
      :style="style"
    >
      <MentionMemberPicker
        :members="members"
        :highlight-index="highlightIndex"
        @pick="emit('pick', $event)"
      />
    </div>
  </Teleport>
</template>

<style scoped lang="scss">
.composer-mention-popover {
  position: fixed;
  z-index: 4000;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: var(--radius-md, 8px);
  border: 1px solid var(--color-border, #e5e7eb);
  background: var(--color-bg-elevated, #fff);
  box-shadow: var(--shadow-md, 0 8px 24px rgba(15, 23, 42, 0.12));
}
</style>
