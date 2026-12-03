import { onUnmounted, watch, type Ref } from 'vue';
import { handleScrollPanelWheel, preventRootScrollBoundary } from '@/utils/nestedScrollChain';

type ScrollBoundaryLockOptions = {
  /** Enable nested scroll chaining before root boundary lock (e.g. message feed). */
  chain?: boolean;
};

export function useScrollBoundaryLock(
  rootRef: Ref<HTMLElement | null>,
  options: ScrollBoundaryLockOptions = {}
) {
  let attachedEl: HTMLElement | null = null;

  function onWheel(event: WheelEvent) {
    const root = rootRef.value;
    if (!root) {
      return;
    }

    if (options.chain) {
      handleScrollPanelWheel(event, root);
      return;
    }

    preventRootScrollBoundary(event, root);
  }

  function detach() {
    attachedEl?.removeEventListener('wheel', onWheel);
    attachedEl = null;
  }

  function attach(el: HTMLElement) {
    if (attachedEl === el) {
      return;
    }
    detach();
    el.addEventListener('wheel', onWheel, { passive: false });
    attachedEl = el;
  }

  watch(
    rootRef,
    (el) => {
      if (el) {
        attach(el);
      } else {
        detach();
      }
    },
    { immediate: true }
  );

  onUnmounted(detach);
}
