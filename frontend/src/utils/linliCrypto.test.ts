import { describe, expect, it } from 'vitest';
import {
  buildEncryptedRequest,
  decryptByAes,
  decryptByBase64,
  decryptByRsa,
  decryptEncryptedResponse,
  encryptByAes,
  encryptByBase64,
  encryptByRsa,
  randomAesPassword
} from '@/utils/linliCrypto';

const REQUEST_PUBLIC_KEY =
  'MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAKoR8mX0rGKLqzcWmOzbfj64K8ZIgOdHnzkXSOVOZbFu/TJhZ7rFAN+eaGkl3C4buccQd/EjEsj9ir7ijT7h96MCAwEAAQ==';
const REQUEST_PRIVATE_KEY =
  'MIIBVAIBADANBgkqhkiG9w0BAQEFAASCAT4wggE6AgEAAkEAqhHyZfSsYourNxaY7Nt+PrgrxkiA50efORdI5U5lsW79MmFnusUA355oaSXcLhu5xxB38SMSyP2KvuKNPuH3owIDAQABAkAfoiLyL+Z4lf4Myxk6xUDgLaWGximj20CUf+5BKKnlrK+Ed8gAkM0HqoTt2UZwA5E2MzS4EI2gjfQhz5X28uqxAiEA3wNFxfrCZlSZHb0gn2zDpWowcSxQAgiCstxGUoOqlW8CIQDDOerGKH5OmCJ4Z21v+F25WaHYPxCFMvwxpcw99EcvDQIgIdhDTIqD2jfYjPTY8Jj3EDGPbH2HHuffvflECt3Ek60CIQCFRlCkHpi7hthhYhovyloRYsM+IS9h/0BzlEAuO0ktMQIgSPT3aFAgJYwKpqRYKlLDVcflZFCKY7u3UP8iWi1Qw0Y=';
const RESPONSE_PUBLIC_KEY =
  'MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAJnNwrj4hi/y3CCJu868ghCG5dUj8wZK++RNlTLcXoMmdZWEQ/u02RgD5LyLAXGjLOjbMtC+/J9qofpSGTKSx/MCAwEAAQ==';
const RESPONSE_PRIVATE_KEY =
  'MIIBVAIBADANBgkqhkiG9w0BAQEFAASCAT4wggE6AgEAAkEAmc3CuPiGL/LcIIm7zryCEIbl1SPzBkr75E2VMtxegyZ1lYRD+7TZGAPkvIsBcaMs6Nsy0L78n2qh+lIZMpLH8wIDAQABAkEAk82Mhz0tlv6IVCyIcw/s3f0E+WLmtPFyR9/WtV3Y5aaejUkU60JpX4m5xNR2VaqOLTZAYjW8Wy0aXr3zYIhhQQIhAMfqR9oFdYw1J9SsNc+CrhugAvKTi0+BF6VoL6psWhvbAiEAxPPNTmrkmrXwdm/pQQu3UOQmc2vCZ5tiKpW10CgJi8kCIFGkL6utxw93Ncj4exE/gPLvKcT+1Emnoox+O9kRXss5AiAMtYLJDaLEzPrAWcZeeSgSIzbL+ecokmFKSDDcRske6QIgSMkHedwND1olF8vlKsJUGK3BcdtM8w4Xq7BpSBwsloE=';

describe('linliCrypto', () => {
  it('generates 32-char AES password', () => {
    const key = randomAesPassword();
    expect(key).toHaveLength(32);
  });

  it('roundtrips AES encrypt/decrypt', () => {
    const password = randomAesPassword();
    const plain = '{"username":"admin"}';
    const encrypted = encryptByAes(plain, password);
    expect(decryptByAes(encrypted, password)).toBe(plain);
  });

  it('roundtrips base64 helpers', () => {
    const plain = randomAesPassword();
    expect(decryptByBase64(encryptByBase64(plain))).toBe(plain);
  });

  it('roundtrips request RSA key transport', () => {
    const aesPassword = randomAesPassword();
    const encryptedHeader = encryptByRsa(encryptByBase64(aesPassword), REQUEST_PUBLIC_KEY);
    const decryptedAes = decryptByBase64(decryptByRsa(encryptedHeader, REQUEST_PRIVATE_KEY));
    expect(decryptedAes).toBe(aesPassword);
  });

  it('roundtrips response RSA key transport', () => {
    const aesPassword = randomAesPassword();
    const encryptedHeader = encryptByRsa(encryptByBase64(aesPassword), RESPONSE_PUBLIC_KEY);
    const decryptedAes = decryptByBase64(decryptByRsa(encryptedHeader, RESPONSE_PRIVATE_KEY));
    expect(decryptedAes).toBe(aesPassword);
  });

  it('builds decryptable encrypted login request body', () => {
    const plain = JSON.stringify({ clientId: 'demo', grantType: 'password' });
    const encrypted = buildEncryptedRequest(plain, REQUEST_PUBLIC_KEY);
    const aesPassword = decryptByBase64(
      decryptByRsa(encrypted.headers['encrypt-key']!, REQUEST_PRIVATE_KEY)
    );
    expect(decryptByAes(encrypted.body, aesPassword)).toBe(plain);
  });

  it('decrypts simulated encrypted API response', () => {
    const plain = JSON.stringify({ code: 200, data: { access_token: 't1' } });
    const aesPassword = randomAesPassword();
    const encryptedBody = encryptByAes(plain, aesPassword);
    const encryptKey = encryptByRsa(encryptByBase64(aesPassword), RESPONSE_PUBLIC_KEY);
    const decrypted = decryptEncryptedResponse(encryptedBody, encryptKey, RESPONSE_PRIVATE_KEY);
    expect(JSON.parse(decrypted)).toEqual({ code: 200, data: { access_token: 't1' } });
  });
});
