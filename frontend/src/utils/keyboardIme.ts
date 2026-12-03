import { ref, type Ref } from 'vue';

/** Legacy IME keydown often reports keyCode 229. */
const IME_KEYCODE = 229;

/**
 * True when Enter should not trigger send — IME is composing or confirming candidates.
 */
export function shouldIgnoreEnterForSend(
  e: KeyboardEvent,
  composingRef?: Ref<boolean>
): boolean {
  if (e.isComposing) return true;
  if (composingRef?.value) return true;
  if (e.keyCode === IME_KEYCODE) return true;
  return false;
}

/**
 * Tracks composition state; defers clearing until after keydown that ends composition.
 */
export function useImeComposing() {
  const composing = ref(false);

  function onCompositionStart() {
    composing.value = true;
  }

  function onCompositionEnd() {
    requestAnimationFrame(() => {
      composing.value = false;
    });
  }

  return { composing, onCompositionStart, onCompositionEnd };
}
