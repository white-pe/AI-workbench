/** 本地开发默认用户（仅 import.meta.env.DEV 生效；生产构建忽略）。 */
export const DEV_SESSION_TOKEN = '__dev_default_user__';

export interface DevDefaultUser {
  /** 与后端 X-Linli-User-Id 一致，保持字符串避免雪花 id 精度丢失 */
  userId: string;
  nickName: string;
}

export function getDevDefaultUser(): DevDefaultUser | null {
  if (!import.meta.env.DEV) return null;
  const raw = import.meta.env.VITE_DEV_DEFAULT_USER_ID?.trim();
  if (!raw || !/^\d+$/.test(raw)) return null;
  const nickName =
    import.meta.env.VITE_DEV_DEFAULT_USER_NICKNAME?.trim() || `用户 ${raw}`;
  return { userId: raw, nickName };
}

export function isDevDefaultSessionToken(token: string | null | undefined): boolean {
  return token === DEV_SESSION_TOKEN;
}
