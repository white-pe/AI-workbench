export const SESSION_SECTION_HEADER_HEIGHT = 36;
export const SESSION_SECTION_MIN_BODY = 72;
export const SESSION_SECTION_DEFAULT_RATIOS = [0.5, 0.32, 0.18] as const;

export type SessionSectionKey = 'workflow' | 'files' | 'members';

export interface SessionRightSectionsState {
  workflow: boolean;
  files: boolean;
  members: boolean;
}

export const SESSION_SECTION_KEYS: SessionSectionKey[] = ['workflow', 'files', 'members'];

export interface SessionRightSectionSizes {
  workflow: number;
  files: number;
  members: number;
}

export function expandedSectionMinHeight(): number {
  return SESSION_SECTION_HEADER_HEIGHT + SESSION_SECTION_MIN_BODY;
}

export function minSectionHeight(
  key: SessionSectionKey,
  collapsed: SessionRightSectionsState
): number {
  return collapsed[key] ? SESSION_SECTION_HEADER_HEIGHT : expandedSectionMinHeight();
}

export function sizesToArray(sizes: SessionRightSectionSizes): [number, number, number] {
  return [sizes.workflow, sizes.files, sizes.members];
}

export function arrayToSizes(values: number[]): SessionRightSectionSizes {
  return {
    workflow: values[0] ?? SESSION_SECTION_HEADER_HEIGHT,
    files: values[1] ?? SESSION_SECTION_HEADER_HEIGHT,
    members: values[2] ?? SESSION_SECTION_HEADER_HEIGHT
  };
}

/** Minimum container height to show all three sections at expanded minimums. */
export function minimumContainerHeight(collapsed: SessionRightSectionsState): number {
  return SESSION_SECTION_KEYS.reduce((sum, key) => sum + minSectionHeight(key, collapsed), 0);
}

export function defaultSectionSizes(
  containerHeight: number,
  collapsed: SessionRightSectionsState
): SessionRightSectionSizes {
  const total = Math.max(containerHeight, minimumContainerHeight(collapsed));
  const expandedKeys = SESSION_SECTION_KEYS.filter((key) => !collapsed[key]);
  const collapsedCount = SESSION_SECTION_KEYS.length - expandedKeys.length;
  const reservedForCollapsed = collapsedCount * SESSION_SECTION_HEADER_HEIGHT;
  let remaining = total - reservedForCollapsed;

  const sizes: SessionRightSectionSizes = {
    workflow: SESSION_SECTION_HEADER_HEIGHT,
    files: SESSION_SECTION_HEADER_HEIGHT,
    members: SESSION_SECTION_HEADER_HEIGHT
  };

  if (expandedKeys.length === 0) {
    return sizes;
  }

  const expandedMinTotal = expandedKeys.length * expandedSectionMinHeight();
  if (remaining < expandedMinTotal) {
    const scale = remaining / expandedMinTotal;
    for (const key of expandedKeys) {
      sizes[key] = Math.round(expandedSectionMinHeight() * scale);
    }
    return clampSessionSectionSizes(sizes, total, collapsed);
  }

  const ratioByKey: Record<SessionSectionKey, number> = {
    workflow: SESSION_SECTION_DEFAULT_RATIOS[0],
    files: SESSION_SECTION_DEFAULT_RATIOS[1],
    members: SESSION_SECTION_DEFAULT_RATIOS[2]
  };
  const ratioSum = expandedKeys.reduce((sum, key) => sum + ratioByKey[key], 0);

  for (const key of expandedKeys) {
    sizes[key] = Math.round((remaining * ratioByKey[key]) / ratioSum);
  }

  return clampSessionSectionSizes(sizes, total, collapsed);
}

export function clampSessionSectionSizes(
  sizes: SessionRightSectionSizes,
  containerHeight: number,
  collapsed: SessionRightSectionsState
): SessionRightSectionSizes {
  const total = Math.max(containerHeight, minimumContainerHeight(collapsed));
  const next: SessionRightSectionSizes = { ...sizes };

  for (const key of SESSION_SECTION_KEYS) {
    const min = minSectionHeight(key, collapsed);
    if (collapsed[key]) {
      next[key] = SESSION_SECTION_HEADER_HEIGHT;
    } else {
      next[key] = Math.max(min, Math.round(next[key]));
    }
  }

  let sum = SESSION_SECTION_KEYS.reduce((acc, key) => acc + next[key], 0);
  if (sum <= total) {
    const expandedKeys = SESSION_SECTION_KEYS.filter((key) => !collapsed[key]);
    if (expandedKeys.length > 0 && sum < total) {
      const extra = total - sum;
      const weights = expandedKeys.map((key) => next[key]);
      const weightSum = weights.reduce((a, b) => a + b, 0) || 1;
      expandedKeys.forEach((key, index) => {
        next[key] += Math.round((extra * weights[index]) / weightSum);
      });
      sum = SESSION_SECTION_KEYS.reduce((acc, key) => acc + next[key], 0);
    }
    if (sum <= total) return next;
  }

  const expandedKeys = SESSION_SECTION_KEYS.filter((key) => !collapsed[key]);
  let overflow = sum - total;

  const shrinkable = expandedKeys.map((key) => next[key] - minSectionHeight(key, collapsed));
  const shrinkableSum = shrinkable.reduce((a, b) => a + b, 0);

  if (shrinkableSum > 0) {
    expandedKeys.forEach((key, index) => {
      const reducible = shrinkable[index];
      const delta = Math.min(reducible, Math.round((overflow * reducible) / shrinkableSum));
      next[key] -= delta;
    });
    return clampSessionSectionSizes(next, total, collapsed);
  }

  for (const key of SESSION_SECTION_KEYS) {
    next[key] = minSectionHeight(key, collapsed);
  }
  return next;
}

/** Scale stored sizes when container height changes (keeps relative proportions). */
export function scaleSectionSizes(
  sizes: SessionRightSectionSizes,
  oldHeight: number,
  newHeight: number,
  collapsed: SessionRightSectionsState
): SessionRightSectionSizes {
  if (oldHeight <= 0 || newHeight <= 0) {
    return defaultSectionSizes(newHeight, collapsed);
  }
  const scaled = arrayToSizes(
    sizesToArray(sizes).map((value) => Math.round((value * newHeight) / oldHeight))
  );
  return clampSessionSectionSizes(scaled, newHeight, collapsed);
}
