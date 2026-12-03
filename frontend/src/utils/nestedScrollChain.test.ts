// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  findNestedScrollTarget,
  handleScrollPanelWheel,
  handleWheelScrollChain,
  isVerticallyScrollable,
  wheelDeltaYPixels
} from '@/utils/nestedScrollChain';

const DOM_DELTA_LINE = 1;

function styleOverflowY(overflowY: string) {
  vi.spyOn(window, 'getComputedStyle').mockReturnValue({ overflowY } as CSSStyleDeclaration);
}

function wheelEvent(
  init: Partial<WheelEvent> & { target: EventTarget | null; deltaY?: number }
): WheelEvent {
  let defaultPrevented = false;
  return {
    deltaY: 0,
    deltaMode: 0,
    get defaultPrevented() {
      return defaultPrevented;
    },
    preventDefault() {
      defaultPrevented = true;
    },
    ...init
  } as WheelEvent;
}

function scrollPanel(
  partial: {
    scrollTop?: number;
    scrollHeight?: number;
    clientHeight?: number;
    className?: string;
  } = {}
): HTMLDivElement {
  const el = document.createElement('div');
  el.className = partial.className ?? '';
  el.scrollTop = partial.scrollTop ?? 0;
  Object.defineProperty(el, 'scrollHeight', { value: partial.scrollHeight ?? 200, configurable: true });
  Object.defineProperty(el, 'clientHeight', { value: partial.clientHeight ?? 100, configurable: true });
  return el;
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('wheelDeltaYPixels', () => {
  it('scales line mode', () => {
    const event = wheelEvent({ deltaY: 3, deltaMode: DOM_DELTA_LINE, target: null });
    expect(wheelDeltaYPixels(event)).toBe(48);
  });
});

describe('isVerticallyScrollable', () => {
  it('returns false when content fits', () => {
    styleOverflowY('auto');
    const el = scrollPanel({ scrollHeight: 100, clientHeight: 100 });
    expect(isVerticallyScrollable(el)).toBe(false);
  });

  it('returns true when overflow-y auto and content overflows', () => {
    styleOverflowY('auto');
    const el = scrollPanel({ scrollHeight: 200, clientHeight: 100 });
    expect(isVerticallyScrollable(el)).toBe(true);
  });
});

describe('handleWheelScrollChain', () => {
  it('does not preventDefault when chain target cannot scroll', () => {
    styleOverflowY('auto');

    const feed = scrollPanel({ scrollTop: 100, scrollHeight: 200, clientHeight: 100 });
    const nested = scrollPanel({ scrollTop: 100, scrollHeight: 200, clientHeight: 100 });
    feed.appendChild(nested);
    const leaf = document.createElement('span');
    nested.appendChild(leaf);

    const event = wheelEvent({ target: leaf, deltaY: 100 });
    handleWheelScrollChain(event, feed);
    expect(event.defaultPrevented).toBe(false);
  });

  it('chains to feed and preventDefault when nested is at bottom and feed can scroll', () => {
    styleOverflowY('auto');

    const feed = scrollPanel({ scrollTop: 0, scrollHeight: 400, clientHeight: 100 });
    const nested = scrollPanel({ scrollTop: 100, scrollHeight: 200, clientHeight: 100 });
    feed.appendChild(nested);
    const leaf = document.createElement('span');
    nested.appendChild(leaf);

    const event = wheelEvent({ target: leaf, deltaY: 10 });
    handleWheelScrollChain(event, feed);
    expect(event.defaultPrevented).toBe(true);
    expect(feed.scrollTop).toBeGreaterThan(0);
  });
});

describe('handleScrollPanelWheel', () => {
  it('does not preventDefault when feed is at bottom but nested is mid-scroll', () => {
    styleOverflowY('auto');

    const feed = scrollPanel({ scrollTop: 100, scrollHeight: 200, clientHeight: 100 });
    const nested = scrollPanel({ scrollTop: 20, scrollHeight: 200, clientHeight: 100 });
    feed.appendChild(nested);
    const leaf = document.createElement('span');
    nested.appendChild(leaf);

    const event = wheelEvent({ target: leaf, deltaY: 10 });
    handleScrollPanelWheel(event, feed);
    expect(event.defaultPrevented).toBe(false);
  });

  it('preventDefault on feed bottom when pointer is not over nested scroll', () => {
    styleOverflowY('visible');

    const feed = scrollPanel({ scrollTop: 100, scrollHeight: 200, clientHeight: 100 });
    const leaf = document.createElement('span');
    feed.appendChild(leaf);

    const event = wheelEvent({ target: leaf, deltaY: 10 });
    handleScrollPanelWheel(event, feed);
    expect(event.defaultPrevented).toBe(true);
  });

  it('does not preventDefault when nested and feed are both at bottom', () => {
    styleOverflowY('auto');

    const feed = scrollPanel({ scrollTop: 100, scrollHeight: 200, clientHeight: 100 });
    const nested = scrollPanel({ scrollTop: 100, scrollHeight: 200, clientHeight: 100 });
    feed.appendChild(nested);
    const leaf = document.createElement('span');
    nested.appendChild(leaf);

    const event = wheelEvent({ target: leaf, deltaY: 10 });
    handleScrollPanelWheel(event, feed);
    expect(event.defaultPrevented).toBe(false);
  });

  it('findNestedScrollTarget returns innermost scrollable', () => {
    styleOverflowY('auto');

    const feed = scrollPanel({ scrollHeight: 400, clientHeight: 100 });
    const outer = scrollPanel({ scrollHeight: 300, clientHeight: 100 });
    const inner = scrollPanel({ scrollHeight: 200, clientHeight: 100 });
    feed.appendChild(outer);
    outer.appendChild(inner);
    const leaf = document.createElement('span');
    inner.appendChild(leaf);

    expect(findNestedScrollTarget(leaf, feed)).toBe(inner);
  });
});
