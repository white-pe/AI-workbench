import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { useAuthStore } from '@/store/auth';
import { buildAuthHeaders } from '@/utils/authHeaders';
import { installLocalStorageMock, resetTestStorage } from '@/test/mocks/localStorage';

installLocalStorageMock();

vi.mock('@/api/auth', () => import('@/test/mocks/authApi'));
vi.mock('@/router', () => import('@/test/mocks/router'));

describe('authHeaders', () => {
  beforeEach(() => {
    resetTestStorage();
    setActivePinia(createPinia());
    vi.stubEnv('DEV', true);
    vi.stubEnv('VITE_DEV_DEFAULT_USER_ID', '2064888045353209857');
    vi.stubEnv('VITE_DEV_DEFAULT_USER_NICKNAME', '本地测试');
  });

  it('sends exact snowflake user id and encoded nickname in auth headers', async () => {
    const store = useAuthStore();
    await store.restoreSession();
    const headers = buildAuthHeaders();
    expect(headers['X-Linli-User-Id']).toBe('2064888045353209857');
    expect(headers['X-Linli-User-Nickname']).toBe(
      encodeURIComponent('本地测试')
    );
    expect(store.userId).toBeNull();
    expect(store.isAuthenticated).toBe(true);
  });
});
