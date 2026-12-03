const SCROLL_CHAIN_EPS = 1;
const WHEEL_LINE_HEIGHT_PX = 16;

const VERTICAL_OVERFLOW_VALUES = new Set(['auto', 'scroll', 'overlay']);

export function isVerticallyScrollable(el: HTMLElement): boolean {
  const style = getComputedStyle(el);
  if (!VERTICAL_OVERFLOW_VALUES.has(style.overflowY)) {
    return false;
  }
  return el.scrollHeight > el.clientHeight + SCROLL_CHAIN_EPS;
}

/** First vertically scrollable ancestor between `from` and `feedRoot` (exclusive). */
export function findNestedScrollTarget(
  from: EventTarget | null,
  feedRoot: HTMLElement
): HTMLElement | null {
  if (!(from instanceof Element)) {
    return null;
  }

  let el: HTMLElement | null = from instanceof HTMLElement ? from : from.parentElement;
  while (el && el !== feedRoot) {
    if (isVerticallyScrollable(el)) {
      return el;
    }
    el = el.parentElement;
  }
  return null;
}

/**
 * After `after` hits a scroll boundary, pick the next ancestor that can still
 * scroll in `deltaY` direction: thought/tool block → process list → feed.
 */
function findChainScrollTarget(
  after: HTMLElement,
  feedRoot: HTMLElement,
  deltaY: number
): HTMLElement {
  let el = after.parentElement;
  while (el && el !== feedRoot) {
    if (!isVerticallyScrollable(el)) {
      el = el.parentElement;
      continue;
    }
    const canScrollInDirection =
      (deltaY > 0 && !isAtScrollBottom(el)) || (deltaY < 0 && !isAtScrollTop(el));
    if (canScrollInDirection) {
      return el;
    }
    el = el.parentElement;
  }
  return feedRoot;
}

export function isAtScrollTop(el: HTMLElement): boolean {
  return el.scrollTop <= SCROLL_CHAIN_EPS;
}

export function isAtScrollBottom(el: HTMLElement): boolean {
  return el.scrollTop + el.clientHeight >= el.scrollHeight - SCROLL_CHAIN_EPS;
}

export function isAtVerticalWheelBoundary(el: HTMLElement, deltaY: number): boolean {
  if (deltaY < 0) {
    return isAtScrollTop(el);
  }
  if (deltaY > 0) {
    return isAtScrollBottom(el);
  }
  return true;
}

/** Pixel delta for manual scroll chaining (normalizes line/page wheel modes). */
export function wheelDeltaYPixels(event: WheelEvent, scrollHost?: HTMLElement): number {
  if (event.deltaMode === WheelEvent.DOM_DELTA_LINE) {
    return event.deltaY * WHEEL_LINE_HEIGHT_PX;
  }
  if (event.deltaMode === WheelEvent.DOM_DELTA_PAGE) {
    const pageHeight = scrollHost?.clientHeight ?? 0;
    return event.deltaY * pageHeight;
  }
  return event.deltaY;
}

/** Stop wheel from propagating to the document when `scrollRoot` is at a vertical boundary. */
export function preventRootScrollBoundary(event: WheelEvent, scrollRoot: HTMLElement): void {
  if (event.deltaY === 0) {
    return;
  }

  const scrollingUp = event.deltaY < 0;
  const scrollingDown = event.deltaY > 0;
  const atBoundary =
    (scrollingUp && isAtScrollTop(scrollRoot)) || (scrollingDown && isAtScrollBottom(scrollRoot));

  if (atBoundary) {
    event.preventDefault();
  }
}

/** Nested scroll chain (when applicable) plus root boundary lock for a scroll panel. */
export function handleScrollPanelWheel(event: WheelEvent, scrollRoot: HTMLElement): void {
  handleWheelScrollChain(event, scrollRoot);
  if (event.defaultPrevented) {
    return;
  }

  const nested = findNestedScrollTarget(event.target, scrollRoot);
  if (nested && !isAtVerticalWheelBoundary(nested, event.deltaY)) {
    return;
  }

  if (nested && isAtVerticalWheelBoundary(nested, event.deltaY)) {
    const deltaY = wheelDeltaYPixels(event, nested);
    const chainTarget = findChainScrollTarget(nested, scrollRoot, deltaY);
    if (!isScrollableInDirection(chainTarget, event.deltaY)) {
      return;
    }
  }

  preventRootScrollBoundary(event, scrollRoot);
}

/**
 * When wheel occurs over a nested scroll panel at its vertical boundary,
 * scroll the next scrollable ancestor (process list, then feed).
 */
export function handleWheelScrollChain(event: WheelEvent, feedRoot: HTMLElement): void {
  if (event.deltaY === 0) {
    return;
  }

  const nested = findNestedScrollTarget(event.target, feedRoot);
  if (!nested) {
    return;
  }

  const deltaY = wheelDeltaYPixels(event, nested);
  const shouldChain = isAtVerticalWheelBoundary(nested, event.deltaY);

  if (!shouldChain) {
    return;
  }

  const chainTarget = findChainScrollTarget(nested, feedRoot, deltaY);
  const scrollTopBefore = chainTarget.scrollTop;
  const maxScrollTop = Math.max(0, chainTarget.scrollHeight - chainTarget.clientHeight);
  const nextScrollTop = Math.max(0, Math.min(maxScrollTop, scrollTopBefore + deltaY));
  chainTarget.scrollTop = nextScrollTop;
  if (chainTarget.scrollTop !== scrollTopBefore) {
    event.preventDefault();
  }
}

function isScrollableInDirection(el: HTMLElement, deltaY: number): boolean {
  if (deltaY < 0) {
    return !isAtScrollTop(el);
  }
  if (deltaY > 0) {
    return !isAtScrollBottom(el);
  }
  return false;
}
