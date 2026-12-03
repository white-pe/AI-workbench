import {
  buildEncryptedRequest,
  decryptEncryptedResponse,
  ENCRYPT_HEADER
} from '@/utils/linliCrypto';

export interface LinliResponse<T> {
  code: number;
  msg: string;
  data: T;
}

export interface CaptchaResult {
  captchaEnabled: boolean;
  uuid?: string;
  img?: string;
}

export interface LoginPayload {
  username: string;
  password: string;
  code?: string;
  uuid?: string;
}

export interface LoginVo {
  access_token: string;
  refresh_token?: string;
  expire_in: number;
  refresh_expire_in?: number;
  client_id: string;
  scope?: string;
  openid?: string;
}

export interface SysUserInfo {
  userId: number;
  nickName: string;
  userName?: string;
}

export interface UserInfoResult {
  user: SysUserInfo;
}

const CLIENT_ID = import.meta.env.VITE_LINLI_CLIENT_ID ?? 'e5cd7e4891bf95d1d19206ce24a7b32e';
const ENCRYPT_PUBLIC_KEY = import.meta.env.VITE_API_ENCRYPT_PUBLIC_KEY ?? '';
const DECRYPT_PRIVATE_KEY = import.meta.env.VITE_API_DECRYPT_PRIVATE_KEY ?? '';

function requireCryptoKeys() {
  if (!ENCRYPT_PUBLIC_KEY || !DECRYPT_PRIVATE_KEY) {
    throw new Error('缺少 API 加解密密钥，请配置 VITE_API_ENCRYPT_PUBLIC_KEY 与 VITE_API_DECRYPT_PRIVATE_KEY');
  }
}

export function parseLoginResponse(raw: LinliResponse<LoginVo>): LoginVo {
  if (raw.code !== 200 || !raw.data?.access_token) {
    throw new Error(raw.msg || '登录失败');
  }
  return raw.data;
}

export async function fetchCaptcha(): Promise<CaptchaResult> {
  const res = await fetch('/auth/code');
  if (!res.ok) {
    throw new Error(`获取验证码失败（${res.status}）`);
  }
  const body = (await res.json()) as LinliResponse<CaptchaResult>;
  if (body.code !== 200) {
    throw new Error(body.msg || '获取验证码失败');
  }
  return body.data ?? { captchaEnabled: false };
}

export async function login(payload: LoginPayload): Promise<LoginVo> {
  requireCryptoKeys();
  const requestBody = JSON.stringify({
    clientId: CLIENT_ID,
    grantType: 'password',
    username: payload.username,
    password: payload.password,
    ...(payload.code ? { code: payload.code } : {}),
    ...(payload.uuid ? { uuid: payload.uuid } : {})
  });
  const encrypted = buildEncryptedRequest(requestBody, ENCRYPT_PUBLIC_KEY);
  const res = await fetch('/auth/login', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...encrypted.headers
    },
    body: encrypted.body
  });
  const encryptedText = await res.text();
  const decryptedText = decryptEncryptedResponse(
    encryptedText,
    res.headers.get(ENCRYPT_HEADER),
    DECRYPT_PRIVATE_KEY
  );
  let body: LinliResponse<LoginVo>;
  try {
    body = JSON.parse(decryptedText) as LinliResponse<LoginVo>;
  } catch {
    throw new Error('登录响应解析失败');
  }
  if (!res.ok) {
    throw new Error(body.msg || `登录失败（${res.status}）`);
  }
  return parseLoginResponse(body);
}

export async function logout(accessToken: string, clientId: string): Promise<void> {
  try {
    await fetch('/auth/logout', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${accessToken}`,
        clientid: clientId
      }
    });
  } catch {
    /* 本地清 session 优先 */
  }
}

export async function fetchUserInfo(accessToken: string, clientId: string): Promise<SysUserInfo> {
  const res = await fetch('/system/user/getInfo', {
    headers: {
      Authorization: `Bearer ${accessToken}`,
      clientid: clientId
    }
  });
  if (!res.ok) {
    throw new Error(`获取用户信息失败（${res.status}）`);
  }
  const body = (await res.json()) as LinliResponse<UserInfoResult>;
  if (body.code !== 200 || !body.data?.user?.userId) {
    throw new Error(body.msg || '获取用户信息失败');
  }
  return body.data.user;
}

export function getLinliClientId(): string {
  return CLIENT_ID;
}
