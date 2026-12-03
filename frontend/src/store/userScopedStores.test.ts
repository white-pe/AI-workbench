import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { hydrateUserScopedStores, resetUserScopedStores } from '@/store/userScopedStores';
import { useEventFolderStore } from '@/store/eventFolders';
import { useNotificationStore } from '@/store/notification';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';

vi.mock('@/api/events', () => ({
  listEvents: vi.fn().mockResolvedValue([{ id: 'evt-2', title: '账号 B 任务' }])
}));

vi.mock('@/api/eventFolders', () => ({
  listEventFolders: vi.fn().mockResolvedValue({ folders: [] })
}));

vi.mock('@/api/notifications', () => ({
  listNotifications: vi.fn().mockResolvedValue({ items: [{ id: 'n1', read: false }] })
}));

vi.mock('@/api/users', () => ({
  getMe: vi.fn().mockResolvedValue({ nickName: '账号 B' })
}));

describe('userScopedStores', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it('reset clears cached user data', async () => {
    const eventStore = useWorkbenchEventStore();
    const folderStore = useEventFolderStore();
    const notificationStore = useNotificationStore();

    eventStore.events = [{ id: 'evt-1', title: '账号 A 任务' } as never];
    eventStore.currentEventId = 'evt-1';
    folderStore.folders = [{ id: 'f1', name: '文件夹', eventIds: ['evt-1'] } as never];
    folderStore.eventIdToFolderId = { 'evt-1': 'f1' };
    notificationStore.items = [{ id: 'old', read: false } as never];

    await resetUserScopedStores();

    expect(eventStore.events).toEqual([]);
    expect(eventStore.currentEventId).toBe('');
    expect(folderStore.folders).toEqual([]);
    expect(folderStore.eventIdToFolderId).toEqual({});
    expect(notificationStore.items).toEqual([]);
  });

  it('hydrate reloads events and notifications for the active account', async () => {
    const eventStore = useWorkbenchEventStore();
    const folderStore = useEventFolderStore();
    const notificationStore = useNotificationStore();

    eventStore.events = [{ id: 'evt-1', title: '账号 A 任务' } as never];

    await hydrateUserScopedStores();

    expect(eventStore.events).toEqual([{ id: 'evt-2', title: '账号 B 任务' }]);
    expect(folderStore.foldersEnabled).toBe(true);
    expect(notificationStore.items).toEqual([{ id: 'n1', read: false }]);
  });
});
