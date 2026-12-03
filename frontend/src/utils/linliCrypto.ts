import CryptoJS from 'crypto-js';
import JSEncrypt from 'jsencrypt';

export const ENCRYPT_HEADER = 'encrypt-key';

const CHARSET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';

/** 32 位随机串，对齐 Hutool RandomUtil.randomString(32)。 */
export function randomAesPassword(length = 32): string {
  const values = new Uint32Array(length);
  crypto.getRandomValues(values);
  let out = '';
  for (let i = 0; i < length; i += 1) {
    out += CHARSET[values[i]! % CHARSET.length];
  }
  return out;
}

function toPemPublicKey(key: string): string {
  const body = key.replace(/\s+/g, '');
  return `-----BEGIN PUBLIC KEY-----\n${body}\n-----END PUBLIC KEY-----`;
}

function toPemPrivateKey(key: string): string {
  const body = key.replace(/\s+/g, '');
  return `-----BEGIN RSA PRIVATE KEY-----\n${body}\n-----END RSA PRIVATE KEY-----`;
}

export function encryptByBase64(data: string): string {
  return CryptoJS.enc.Base64.stringify(CryptoJS.enc.Utf8.parse(data));
}

export function decryptByBase64(data: string): string {
  return CryptoJS.enc.Base64.parse(data).toString(CryptoJS.enc.Utf8);
}

/** AES/ECB/PKCS7 + Base64，对齐 Hutool SecureUtil.aes(keyUtf8).encryptBase64。 */
export function encryptByAes(data: string, password: string): string {
  const key = CryptoJS.enc.Utf8.parse(password);
  const encrypted = CryptoJS.AES.encrypt(data, key, {
    mode: CryptoJS.mode.ECB,
    padding: CryptoJS.pad.Pkcs7
  });
  return encrypted.toString();
}

/** 解密 Hutool encryptByAes 产出的 Base64 密文。 */
export function decryptByAes(data: string, password: string): string {
  const key = CryptoJS.enc.Utf8.parse(password);
  const decrypted = CryptoJS.AES.decrypt(data, key, {
    mode: CryptoJS.mode.ECB,
    padding: CryptoJS.pad.Pkcs7
  });
  return decrypted.toString(CryptoJS.enc.Utf8);
}

export function encryptByRsa(data: string, publicKey: string): string {
  const encryptor = new JSEncrypt();
  encryptor.setPublicKey(toPemPublicKey(publicKey));
  const result = encryptor.encrypt(data);
  if (!result) {
    throw new Error('RSA 公钥加密失败');
  }
  return result;
}

export function decryptByRsa(data: string, privateKey: string): string {
  const encryptor = new JSEncrypt();
  encryptor.setPrivateKey(toPemPrivateKey(privateKey));
  const result = encryptor.decrypt(data);
  if (!result) {
    throw new Error('RSA 私钥解密失败');
  }
  return result;
}

export interface EncryptedRequestPayload {
  body: string;
  headers: Record<string, string>;
}

/** 为 POST/PUT 请求生成 encrypt-key 头与 AES 加密 body。 */
export function buildEncryptedRequest(
  jsonBody: string,
  publicKey: string,
  headerFlag = ENCRYPT_HEADER
): EncryptedRequestPayload {
  const aesPassword = randomAesPassword(32);
  const encryptAes = encryptByBase64(aesPassword);
  const encryptPassword = encryptByRsa(encryptAes, publicKey);
  return {
    body: encryptByAes(jsonBody, aesPassword),
    headers: {
      [headerFlag]: encryptPassword
    }
  };
}

/** 若响应带 encrypt-key，解密 body 为 JSON 字符串。 */
export function decryptEncryptedResponse(
  encryptedBody: string,
  encryptKeyHeader: string | null,
  privateKey: string,
  headerFlag = ENCRYPT_HEADER
): string {
  if (!encryptKeyHeader) {
    return encryptedBody;
  }
  void headerFlag;
  const decryptAes = decryptByRsa(encryptKeyHeader, privateKey);
  const aesPassword = decryptByBase64(decryptAes);
  return decryptByAes(encryptedBody, aesPassword);
}
