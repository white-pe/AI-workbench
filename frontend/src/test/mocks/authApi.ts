import { vi } from 'vitest';

export const login = vi.fn();
export const logout = vi.fn();
export const fetchUserInfo = vi.fn();
export const getLinliClientId = vi.fn(() => 'client-demo');
