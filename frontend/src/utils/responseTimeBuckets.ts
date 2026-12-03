import type { DeResponseTimeBucket } from '@/types/dashboard';

export interface ResponseTimeBucketDef {
  maxSeconds: number | null;
  label: string;
}

/** 展示用区间定义；后端 buckets 仅返回 maxSeconds + count */
export const RESPONSE_TIME_BUCKET_DEFS: ResponseTimeBucketDef[] = [
  { maxSeconds: 3 * 60, label: '0-3M' },
  { maxSeconds: 6 * 60, label: '3-6M' },
  { maxSeconds: 10 * 60, label: '6-10M' },
  { maxSeconds: 15 * 60, label: '10-15M' },
  { maxSeconds: null, label: '>15M' }
];

export const RESPONSE_TIME_FAST_MAX_SECONDS = 3 * 60;
export const RESPONSE_TIME_SLOW_MAX_SECONDS = null;

/** 区间 Map / v-for key；null 表示 >15M 档 */
export function responseTimeBucketKey(maxSeconds: number | null | undefined): string {
  return maxSeconds == null ? 'over-15m' : String(maxSeconds);
}

export function responseTimeBucketLabel(maxSeconds: number | null): string {
  return (
    RESPONSE_TIME_BUCKET_DEFS.find((def) => def.maxSeconds === maxSeconds)?.label ?? '—'
  );
}

export type DeResponseTimeBucketDisplay = DeResponseTimeBucket & { label: string };

export function enrichResponseTimeBuckets(
  buckets: DeResponseTimeBucket[]
): DeResponseTimeBucketDisplay[] {
  return buckets.map((bucket) => ({
    ...bucket,
    label: responseTimeBucketLabel(bucket.maxSeconds)
  }));
}

/** 补齐五档区间，保证图表区行数固定（空数据时 count 为 0） */
export function normalizeResponseTimeBuckets(
  buckets: DeResponseTimeBucket[]
): DeResponseTimeBucketDisplay[] {
  const counts = new Map<string, number>();
  for (const bucket of buckets) {
    counts.set(responseTimeBucketKey(bucket.maxSeconds), bucket.count);
  }
  return RESPONSE_TIME_BUCKET_DEFS.map((def) => ({
    maxSeconds: def.maxSeconds,
    count: counts.get(responseTimeBucketKey(def.maxSeconds)) ?? 0,
    label: def.label
  }));
}

export function bucketBarClass(maxSeconds: number | null): 'is-fast' | 'is-watch' | 'is-slow' {
  if (maxSeconds === RESPONSE_TIME_SLOW_MAX_SECONDS) return 'is-slow';
  if (maxSeconds === 10 * 60 || maxSeconds === 15 * 60) return 'is-watch';
  return 'is-fast';
}
