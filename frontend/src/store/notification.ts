import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import * as notificationsApi from '@/api/notifications';
import * as usersApi from '@/api/users';
import type { DeNotificationItem, DeUserSettings } from '@/types/workbench';

export const useNotificationStore = defineStore('notification', () => {
  const items = ref<DeNotificationItem[]>([]);
  const settings = ref<DeUserSettings | null>(null);
  const loading = ref(false);

  const unreadCount = computed(() => items.value.filter((item) => !item.read).length);

  async function initialize() {
    loading.value = true;
    try {
      const [list, me] = await Promise.all([notificationsApi.listNotifications(false, 50), usersApi.getMe()]);
      items.value = list.items;
      settings.value = me;
    } finally {
      loading.value = false;
    }
  }

  function prependFromWs(item: DeNotificationItem) {
    const exists = items.value.some((current) => current.id === item.id);
    if (exists) return;
    items.value.unshift(item);
  }

  async function markRead(notificationId: string) {
    const updated = await notificationsApi.markNotificationRead(notificationId);
    const idx = items.value.findIndex((item) => item.id === notificationId);
    if (idx >= 0) items.value[idx] = updated;
  }

  async function markAllRead() {
    await notificationsApi.readAllNotifications();
    items.value = items.value.map((item) => ({ ...item, read: true }));
  }

  async function updateSettings(payload: Partial<DeUserSettings>) {
    settings.value = await usersApi.patchMeSettings(payload);
  }

  function reset() {
    items.value = [];
    settings.value = null;
    loading.value = false;
  }

  return {
    items,
    settings,
    loading,
    unreadCount,
    reset,
    initialize,
    prependFromWs,
    markRead,
    markAllRead,
    updateSettings
  };
});
