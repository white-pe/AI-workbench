import { describe, expect, it } from 'vitest';
import { normalizeResponseTimeBuckets } from './responseTimeBuckets';

describe('normalizeResponseTimeBuckets', () => {
  it('keeps the >15M bucket when maxSeconds is null', () => {
    const buckets = normalizeResponseTimeBuckets([
      { maxSeconds: 180, count: 1 },
      { maxSeconds: null, count: 3 }
    ]);
    const slow = buckets.find((bucket) => bucket.label === '>15M');
    expect(slow).toEqual({ maxSeconds: null, count: 3, label: '>15M' });
    expect(buckets).toHaveLength(5);
  });
});
