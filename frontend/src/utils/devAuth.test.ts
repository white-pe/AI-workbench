import { afterEach, describe, expect, it, vi } from 'vitest';
import { DEV_SESSION_TOKEN, getDevDefaultUser, isDevDefaultSessionToken } from '@/utils/devAuth';

describe('devAuth', () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('returns null when dev default user id is unset', () => {
    vi.stubEnv('DEV', true);
    vi.stubEnv('VITE_DEV_DEFAULT_USER_ID', '');
    expect(getDevDefaultUser()).toBeNull();
  });

  it('parses dev default user in development', () => {
    vi.stubEnv('DEV', true);
    vi.stubEnv('VITE_DEV_DEFAULT_USER_ID', '5');
    vi.stubEnv('VITE_DEV_DEFAULT_USER_NICKNAME', '本地测试');
    expect(getDevDefaultUser()).toEqual({ userId: '5', nickName: '本地测试' });
  });

  it('preserves snowflake user id as string', () => {
    vi.stubEnv('DEV', true);
    vi.stubEnv('VITE_DEV_DEFAULT_USER_ID', '2064888045353209857');
    expect(getDevDefaultUser()?.userId).toBe('2064888045353209857');
  });

  it('ignores dev default user in production build', () => {
    vi.stubEnv('DEV', false);
    vi.stubEnv('VITE_DEV_DEFAULT_USER_ID', '5');
    expect(getDevDefaultUser()).toBeNull();
  });

  it('detects dev session token marker', () => {
    expect(isDevDefaultSessionToken(DEV_SESSION_TOKEN)).toBe(true);
    expect(isDevDefaultSessionToken('real-token')).toBe(false);
  });
});
