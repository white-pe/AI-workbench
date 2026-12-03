/** 登出清空、登录/AppShell 挂载时重新拉取与用户绑定的 Pinia 数据。 */
export async function resetUserScopedStores(): Promise<void> {
  const [{ useWorkbenchEventStore }, { useEventFolderStore }, { useNotificationStore }] =
    await Promise.all([
      import('@/store/workbenchEvent'),
      import('@/store/eventFolders'),
      import('@/store/notification')
    ]);

  useWorkbenchEventStore().reset();
  useEventFolderStore().reset();
  useNotificationStore().reset();
}

export async function hydrateUserScopedStores(): Promise<void> {
  const [{ useWorkbenchEventStore }, { useEventFolderStore }, { useNotificationStore }] =
    await Promise.all([
      import('@/store/workbenchEvent'),
      import('@/store/eventFolders'),
      import('@/store/notification')
    ]);

  const eventStore = useWorkbenchEventStore();
  const folderStore = useEventFolderStore();
  await Promise.all([
    eventStore.loadEvents(),
    folderStore.loadLayout(),
    useNotificationStore().initialize()
  ]);
}
