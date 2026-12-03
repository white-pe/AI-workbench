import { describe, expect, it } from 'vitest';
import { parseLoginResponse, type LinliResponse, type LoginVo } from '@/api/auth';

describe('parseLoginResponse', () => {
  it('returns login data on success', () => {
    const raw: LinliResponse<LoginVo> = {
      code: 200,
      msg: 'ok',
      data: {
        access_token: 'token-1',
        expire_in: 7200,
        client_id: 'client-1'
      }
    };
    const result = parseLoginResponse(raw);
    expect(result.access_token).toBe('token-1');
    expect(result.client_id).toBe('client-1');
  });

  it('throws on non-200 code', () => {
    const raw: LinliResponse<LoginVo> = {
      code: 500,
      msg: '密码错误',
      data: { access_token: '', expire_in: 0, client_id: '' }
    };
    expect(() => parseLoginResponse(raw)).toThrow('密码错误');
  });

  it('throws when access_token missing', () => {
    const raw = {
      code: 200,
      msg: '令牌无效',
      data: { access_token: '', expire_in: 0, client_id: 'c1' }
    } as LinliResponse<LoginVo>;
    expect(() => parseLoginResponse(raw)).toThrow('令牌无效');
  });
});
