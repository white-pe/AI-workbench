import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { useAuthStore } from '@/store/auth';
import { installLocalStorageMock, resetTestStorage } from '@/test/mocks/localStorage';

installLocalStorageMock();

vi.mock('@/api/auth', () => import('@/test/mocks/authApi'));
vi.mock('@/router', () => import('@/test/mocks/router'));

vi.mock('@/store/userScopedStores', () => ({
  resetUserScopedStores: vi.fn().mockResolvedValue(undefined),
  hydrateUserScopedStores: vi.fn().mockResolvedValue(undefined)
}));

import * as authApi from '@/api/auth';

describe('auth store', () => {
  beforeEach(() => {
    resetTestStorage();
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it('restores session from localStorage and hydrates nickName', async () => {
    localStorage.setItem('linli.accessToken', 'stored-token');
    localStorage.setItem('linli.clientId', 'stored-client');
    localStorage.setItem('linli.userId', '42');
    vi.mocked(authApi.fetchUserInfo).mockResolvedValue({
      userId: 42,
      nickName: '测试用户'
    });

    const store = useAuthStore();
    await store.restoreSession();

    expect(store.isAuthenticated).toBe(true);
    expect(store.nickName).toBe('测试用户');
    expect(store.userId).toBe(42);
  });

  it('clears invalid stored session', async () => {
    localStorage.setItem('linli.accessToken', 'bad-token');
    localStorage.setItem('linli.clientId', 'stored-client');
    localStorage.setItem('linli.userId', '42');
    vi.mocked(authApi.fetchUserInfo).mockRejectedValue(new Error('401'));

    const store = useAuthStore();
    await store.restoreSession();

    expect(store.isAuthenticated).toBe(false);
    expect(localStorage.getItem('linli.accessToken')).toBeNull();
  });

  it('login persists token and user id', async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      access_token: 'new-token',
      expire_in: 3600,
      client_id: 'client-1'
    });
    vi.mocked(authApi.fetchUserInfo).mockResolvedValue({
      userId: 7,
      nickName: 'Alice'
    });

    const store = useAuthStore();
    await store.login('alice', 'secret', { code: '1', uuid: 'u1' });

    expect(store.accessToken).toBe('new-token');
    expect(store.userId).toBe(7);
    expect(localStorage.getItem('linli.accessToken')).toBe('new-token');
    expect(localStorage.getItem('linli.userId')).toBe('7');
    expect(localStorage.getItem('linli.lastUsername')).toBe('alice');
  });

  it('logout clears persisted session', async () => {
    localStorage.setItem('linli.accessToken', 'token');
    localStorage.setItem('linli.clientId', 'client');
    localStorage.setItem('linli.userId', '9');
    localStorage.setItem('linli.lastUsername', 'bob');

    const store = useAuthStore();
    await store.restoreSession();
    await store.logout({ skipApi: true });

    expect(store.isAuthenticated).toBe(false);
    expect(localStorage.getItem('linli.accessToken')).toBeNull();
    expect(localStorage.getItem('linli.lastUsername')).toBe('bob');
  });

  it('applies dev default user when configured and no stored session', async () => {
    vi.stubEnv('DEV', true);
    vi.stubEnv('VITE_DEV_DEFAULT_USER_ID', '5');
    vi.stubEnv('VITE_DEV_DEFAULT_USER_NICKNAME', '本地测试');

    const store = useAuthStore();
    await store.restoreSession();

    expect(store.isAuthenticated).toBe(true);
    expect(store.userId).toBe(5);
    expect(store.nickName).toBe('本地测试');
    expect(authApi.fetchUserInfo).not.toHaveBeenCalled();
    expect(localStorage.getItem('linli.accessToken')).toBe('__dev_default_user__');
  });
});
