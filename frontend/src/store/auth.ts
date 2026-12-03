import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import * as authApi from '@/api/auth';
import {
  DEV_SESSION_TOKEN,
  getDevDefaultUser,
  isDevDefaultSessionToken
} from '@/utils/devAuth';
import { setCurrentUserId } from '@/utils/sessionIdentity';

const STORAGE_ACCESS_TOKEN = 'linli.accessToken';
const STORAGE_CLIENT_ID = 'linli.clientId';
const STORAGE_USER_ID = 'linli.userId';
const STORAGE_LAST_USERNAME = 'linli.lastUsername';

function normalizeUserIdString(uid: string | number): string | null {
  const raw = typeof uid === 'string' ? uid.trim() : String(uid).trim();
  if (!/^\d+$/.test(raw) || raw === '0') return null;
  return raw;
}

function userIdNumberForStore(uid: string): number | null {
  const parsed = Number(uid);
  if (!Number.isSafeInteger(parsed) || parsed <= 0) return null;
  return parsed;
}

function readStorage(key: string): string | null {
  if (typeof localStorage === 'undefined') return null;
  return localStorage.getItem(key);
}

function writeStorage(key: string, value: string) {
  if (typeof localStorage === 'undefined') return;
  localStorage.setItem(key, value);
}

function removeStorage(key: string) {
  if (typeof localStorage === 'undefined') return;
  localStorage.removeItem(key);
}

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(null);
  const clientId = ref<string | null>(null);
  const expireIn = ref<number | null>(null);
  const userId = ref<number | null>(null);
  const nickName = ref<string | null>(null);
  const restored = ref(false);
  let logoutInFlight = false;

  const isAuthenticated = computed(() => {
    const uid = readStorage(STORAGE_USER_ID);
    return Boolean(accessToken.value && uid && /^\d+$/.test(uid.trim()) && uid.trim() !== '0');
  });

  function applySession(
    token: string,
    cid: string,
    uid: string | number,
    name: string,
    expires?: number
  ) {
    const uidStr = normalizeUserIdString(uid);
    if (!uidStr) {
      clearSession();
      return;
    }
    accessToken.value = token;
    clientId.value = cid;
    userId.value = userIdNumberForStore(uidStr);
    nickName.value = name;
    expireIn.value = expires ?? null;
    writeStorage(STORAGE_ACCESS_TOKEN, token);
    writeStorage(STORAGE_CLIENT_ID, cid);
    writeStorage(STORAGE_USER_ID, uidStr);
    setCurrentUserId(uidStr);
  }

  function clearSession() {
    accessToken.value = null;
    clientId.value = null;
    expireIn.value = null;
    userId.value = null;
    nickName.value = null;
    removeStorage(STORAGE_ACCESS_TOKEN);
    removeStorage(STORAGE_CLIENT_ID);
    removeStorage(STORAGE_USER_ID);
  }

  function applyDevDefaultSession() {
    const devUser = getDevDefaultUser();
    if (!devUser) return false;
    applySession(
      DEV_SESSION_TOKEN,
      authApi.getLinliClientId(),
      devUser.userId,
      devUser.nickName
    );
    return true;
  }

  async function restoreSession(): Promise<void> {
    const devUser = getDevDefaultUser();
    const token = readStorage(STORAGE_ACCESS_TOKEN);
    const cid = readStorage(STORAGE_CLIENT_ID);
    const uidRaw = readStorage(STORAGE_USER_ID);
    if (token && cid && uidRaw && /^\d+$/.test(uidRaw.trim()) && uidRaw.trim() !== '0') {
      if (isDevDefaultSessionToken(token) && devUser) {
        applySession(token, cid, devUser.userId, devUser.nickName);
        restored.value = true;
        return;
      }
      accessToken.value = token;
      clientId.value = cid;
      userId.value = userIdNumberForStore(uidRaw.trim());
      setCurrentUserId(uidRaw.trim());
      try {
        const user = await authApi.fetchUserInfo(token, cid);
        nickName.value = user.nickName;
        const resolvedUid = normalizeUserIdString(user.userId);
        if (resolvedUid) {
          userId.value = userIdNumberForStore(resolvedUid);
          writeStorage(STORAGE_USER_ID, resolvedUid);
          setCurrentUserId(resolvedUid);
        }
      } catch {
        clearSession();
      }
    }
    if (!accessToken.value) {
      applyDevDefaultSession();
    }
    restored.value = true;
  }

  async function login(username: string, password: string, captcha?: { code: string; uuid: string }) {
    const loginVo = await authApi.login({
      username,
      password,
      code: captcha?.code,
      uuid: captcha?.uuid
    });
    writeStorage(STORAGE_LAST_USERNAME, username);
    const token = loginVo.access_token;
    const cid = loginVo.client_id || authApi.getLinliClientId();
    const user = await authApi.fetchUserInfo(token, cid);
    applySession(token, cid, user.userId, user.nickName, loginVo.expire_in);
  }

  async function logout(options?: { redirect?: string; skipApi?: boolean }) {
    if (logoutInFlight) return;
    logoutInFlight = true;
    const token = accessToken.value;
    const cid = clientId.value;
    const devDefaultActive = isDevDefaultSessionToken(token);
    clearSession();
    const { resetUserScopedStores, hydrateUserScopedStores } = await import(
      '@/store/userScopedStores'
    );
    await resetUserScopedStores();
    if (!options?.skipApi && token && cid && !devDefaultActive) {
      await authApi.logout(token, cid);
    }
    const redirect = options?.redirect;
    const { default: router } = await import('@/router');
    if (applyDevDefaultSession()) {
      await hydrateUserScopedStores();
      if (router.currentRoute.value.name === 'Login') {
        await router.replace(redirect ? redirect : { path: '/' });
      }
      logoutInFlight = false;
      return;
    }
    if (router.currentRoute.value.name !== 'Login') {
      await router.replace({
        name: 'Login',
        query: redirect ? { redirect } : undefined
      });
    }
    logoutInFlight = false;
  }

  function getLastUsername(): string {
    return readStorage(STORAGE_LAST_USERNAME) ?? '';
  }

  return {
    accessToken,
    clientId,
    expireIn,
    userId,
    nickName,
    restored,
    isAuthenticated,
    restoreSession,
    login,
    logout,
    getLastUsername
  };
});
