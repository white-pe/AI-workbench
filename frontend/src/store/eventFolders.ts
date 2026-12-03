import { ElMessage } from 'element-plus';
import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import * as eventFoldersApi from '@/api/eventFolders';
import { ApiError } from '@/api/client';
import type { DeEventFolder } from '@/types/workbench';

export const useEventFolderStore = defineStore('eventFolders', () => {
  const folders = ref<DeEventFolder[]>([]);
  const eventIdToFolderId = ref<Record<string, string>>({});
  const foldersEnabled = ref(false);
  const loaded = ref(false);

  function applyLayout(layout: { folders: DeEventFolder[] }) {
    folders.value = layout.folders;
    const map: Record<string, string> = {};
    for (const folder of layout.folders) {
      for (const eventId of folder.eventIds) {
        map[eventId] = folder.id;
      }
    }
    eventIdToFolderId.value = map;
  }

  async function loadLayout() {
    try {
      const layout = await eventFoldersApi.listEventFolders();
      applyLayout(layout);
      foldersEnabled.value = true;
    } catch (e) {
      foldersEnabled.value = false;
      if (!(e instanceof ApiError) || e.status !== 503) {
        console.warn('加载文件夹布局失败', e);
      }
    } finally {
      loaded.value = true;
    }
  }

  function setEventFolderLocal(eventId: string, folderId: string | null) {
    const next = { ...eventIdToFolderId.value };
    if (folderId) {
      next[eventId] = folderId;
    } else {
      delete next[eventId];
    }
    eventIdToFolderId.value = next;
    folders.value = folders.value.map((folder) => {
      const without = folder.eventIds.filter((id) => id !== eventId);
      if (folderId === folder.id) {
        return { ...folder, eventIds: [...without, eventId] };
      }
      return { ...folder, eventIds: without };
    });
  }

  async function createFolder(name: string) {
    const folder = await eventFoldersApi.createEventFolder(name);
    folders.value = [...folders.value, folder];
    return folder;
  }

  async function renameFolder(folderId: string, name: string) {
    const updated = await eventFoldersApi.renameEventFolder(folderId, name);
    folders.value = folders.value.map((f) => (f.id === folderId ? updated : f));
  }

  async function deleteFolder(folderId: string) {
    await eventFoldersApi.deleteEventFolder(folderId);
    const released = new Set(
      folders.value.find((f) => f.id === folderId)?.eventIds ?? []
    );
    folders.value = folders.value.filter((f) => f.id !== folderId);
    const next = { ...eventIdToFolderId.value };
    for (const eventId of released) {
      delete next[eventId];
    }
    eventIdToFolderId.value = next;
  }

  async function reorderFolders(orderedIds: string[]) {
    const layout = await eventFoldersApi.reorderEventFolders(orderedIds);
    applyLayout(layout);
  }

  function removeEventFromFolders(eventId: string) {
    setEventFolderLocal(eventId, null);
  }

  async function moveEventToFolder(eventId: string, folderId: string | null) {
    const prev = eventIdToFolderId.value[eventId] ?? null;
    setEventFolderLocal(eventId, folderId);
    try {
      await eventFoldersApi.assignEventFolder(eventId, folderId);
    } catch (e) {
      setEventFolderLocal(eventId, prev);
      ElMessage.error('移动会话失败，请稍后重试');
      throw e;
    }
  }

  const folderById = computed(() => {
    const map: Record<string, DeEventFolder> = {};
    for (const folder of folders.value) {
      map[folder.id] = folder;
    }
    return map;
  });

  function reset() {
    folders.value = [];
    eventIdToFolderId.value = {};
    foldersEnabled.value = false;
    loaded.value = false;
  }

  return {
    folders,
    eventIdToFolderId,
    foldersEnabled,
    loaded,
    folderById,
    reset,
    loadLayout,
    createFolder,
    renameFolder,
    deleteFolder,
    reorderFolders,
    moveEventToFolder,
    removeEventFromFolders,
    setEventFolderLocal
  };
});
