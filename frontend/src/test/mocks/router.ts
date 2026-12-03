import { vi } from 'vitest';

const router = {
  currentRoute: { value: { name: 'TaskGuide' as const } },
  replace: vi.fn()
};

export default router;
