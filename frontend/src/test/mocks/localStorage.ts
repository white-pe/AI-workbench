import { vi } from 'vitest';

export const testStorage = new Map<string, string>();

export function resetTestStorage(): void {
  testStorage.clear();
}

export function installLocalStorageMock(): void {
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => testStorage.get(key) ?? null,
    setItem: (key: string, value: string) => {
      testStorage.set(key, value);
    },
    removeItem: (key: string) => {
      testStorage.delete(key);
    },
    clear: () => {
      testStorage.clear();
    }
  });
}
