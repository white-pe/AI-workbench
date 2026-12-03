import { computed, nextTick, ref, watch, type Ref } from 'vue';
import type { DeMember } from '@/types/workbench';
import {
  filterMembersForQuery,
  findMentionSession,
  replaceMentionInDraft,
  shouldShowMentionPopover,
  type MentionSession
} from '@/utils/mentionComposer';
import {
  findAtomicMentionDeleteRange,
  findIncompleteMentionDeleteRange
} from '@/utils/messageMentions';
import { getTextareaCaretCoordinates, type CaretCoordinates } from '@/utils/textareaCaret';

/** Skip input-driven sync briefly after programmatic draft edits (prevents popover reopen loops). */
let mentionSyncSuppressed = false;

export function useComposerMention(options: {
  draft: Ref<string>;
  members: Ref<DeMember[]>;
  disabled: Ref<boolean>;
  composing: Ref<boolean>;
  managerMemberId?: Ref<string | undefined>;
}) {
  const open = ref(false);
  const session = ref<MentionSession | null>(null);
  const highlightIndex = ref(0);
  const caretCoords = ref<CaretCoordinates>({ top: 0, left: 0, height: 20 });

  const filteredMembers = computed(() => {
    if (!session.value) return [];
    return filterMembersForQuery(options.members.value, session.value.query);
  });

  watch(filteredMembers, (list) => {
    if (!list.length) {
      highlightIndex.value = 0;
      return;
    }
    if (highlightIndex.value >= list.length) {
      highlightIndex.value = list.length - 1;
    }
  });

  function close() {
    open.value = false;
    session.value = null;
    highlightIndex.value = 0;
  }

  function updateCaretCoords(textarea: HTMLTextAreaElement) {
    const pos = textarea.selectionStart ?? 0;
    const next = getTextareaCaretCoordinates(textarea, pos);
    const prev = caretCoords.value;
    if (
      prev.top === next.top &&
      prev.left === next.left &&
      prev.height === next.height
    ) {
      return;
    }
    caretCoords.value = next;
  }

  function syncFromTextarea(textarea: HTMLTextAreaElement | null | undefined) {
    if (mentionSyncSuppressed) return;

    if (!textarea || options.disabled.value || options.composing.value) {
      close();
      return;
    }

    const text = options.draft.value;
    const caret = textarea.selectionStart ?? text.length;
    const found = findMentionSession(text, caret);

    if (!found) {
      close();
      return;
    }

    if (!shouldShowMentionPopover(options.members.value, found.query)) {
      close();
      return;
    }

    const prevStart = session.value?.triggerStart;
    session.value = found;
    open.value = true;
    if (prevStart !== found.triggerStart) {
      highlightIndex.value = 0;
    } else if (highlightIndex.value >= filteredMembers.value.length) {
      highlightIndex.value = Math.max(0, filteredMembers.value.length - 1);
    }

    void nextTick(() => {
      requestAnimationFrame(() => updateCaretCoords(textarea));
    });
  }

  function openAtCursor(textarea: HTMLTextAreaElement | null | undefined) {
    if (!textarea || options.disabled.value) return;

    textarea.focus();
    const text = options.draft.value;
    const caret = textarea.selectionStart ?? text.length;
    const existing = findMentionSession(text, caret);

    if (!existing) {
      const next = `${text.slice(0, caret)}@${text.slice(caret)}`;
      options.draft.value = next;
      void nextTick(() => {
        const newCaret = caret + 1;
        textarea.setSelectionRange(newCaret, newCaret);
        syncFromTextarea(textarea);
      });
      return;
    }

    syncFromTextarea(textarea);
  }

  function applySelection(
    textarea: HTMLTextAreaElement | null | undefined,
    member: DeMember
  ) {
    if (!textarea || !session.value || member.mentionable === false) return;

    const { text, caret } = replaceMentionInDraft(
      options.draft.value,
      session.value,
      member.name.trim()
    );
    options.draft.value = text;
    close();

    void nextTick(() => {
      textarea.focus();
      textarea.setSelectionRange(caret, caret);
    });
  }

  function selectHighlighted(textarea: HTMLTextAreaElement | null | undefined) {
    const list = filteredMembers.value;
    const pickable = list.filter((m) => m.mentionable !== false);
    if (!pickable.length) return;

    const idx = Math.min(highlightIndex.value, list.length - 1);
    const member = list[idx];
    if (member.mentionable === false) {
      const first = pickable[0];
      if (first) applySelection(textarea, first);
      return;
    }
    applySelection(textarea, member);
  }

  function moveHighlight(delta: number) {
    const list = filteredMembers.value;
    if (!list.length) return;
    const next = highlightIndex.value + delta;
    if (next < 0) highlightIndex.value = list.length - 1;
    else if (next >= list.length) highlightIndex.value = 0;
    else highlightIndex.value = next;
  }

  /** Let browser delete one char; skip input-driven sync until DOM + v-model settle. */
  function beginBackspaceSyncGrace(textarea: HTMLTextAreaElement) {
    mentionSyncSuppressed = true;
    void nextTick(() => {
      void nextTick(() => {
        requestAnimationFrame(() => {
          mentionSyncSuppressed = false;
          syncFromTextarea(textarea);
        });
      });
    });
  }

  function isDraftingMentionAt(text: string, caret: number): boolean {
    if (findMentionSession(text, caret)) return true;
    return findIncompleteMentionDeleteRange(text, caret) !== null;
  }

  function handleBackspace(
    e: KeyboardEvent,
    textarea: HTMLTextAreaElement | null | undefined
  ): boolean {
    if (!textarea || e.key !== 'Backspace' || e.altKey || e.ctrlKey || e.metaKey) return false;

    const caret = textarea.selectionStart ?? 0;
    const selEnd = textarea.selectionEnd ?? caret;
    if (caret !== selEnd) return false;

    const text = options.draft.value;
    const atomic = findAtomicMentionDeleteRange(
      text,
      caret,
      options.members.value,
      options.managerMemberId?.value
    );

    if (atomic) {
      e.preventDefault();
      mentionSyncSuppressed = true;
      options.draft.value = text.slice(0, atomic.start) + text.slice(atomic.end);
      close();
      void nextTick(() => {
        textarea.focus();
        textarea.setSelectionRange(atomic.start, atomic.start);
        void nextTick(() => {
          mentionSyncSuppressed = false;
        });
      });
      return true;
    }

    if (isDraftingMentionAt(text, caret)) {
      beginBackspaceSyncGrace(textarea);
    }
    return false;
  }

  function handleKeydown(e: KeyboardEvent, textarea: HTMLTextAreaElement | null | undefined): boolean {
    if (e.key === 'Backspace') {
      return handleBackspace(e, textarea);
    }

    if (!open.value) return false;

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      moveHighlight(1);
      return true;
    }
    if (e.key === 'ArrowUp') {
      e.preventDefault();
      moveHighlight(-1);
      return true;
    }
    if (e.key === 'Enter' || e.key === 'Tab') {
      e.preventDefault();
      selectHighlighted(textarea);
      return true;
    }
    if (e.key === 'Escape') {
      e.preventDefault();
      close();
      return true;
    }
    return false;
  }

  return {
    open,
    session,
    highlightIndex,
    caretCoords,
    filteredMembers,
    close,
    syncFromTextarea,
    openAtCursor,
    applySelection,
    selectHighlighted,
    handleKeydown,
    handleBackspace
  };
}
