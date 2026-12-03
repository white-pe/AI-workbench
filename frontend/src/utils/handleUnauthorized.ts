let handlingUnauthorized = false;

/** 401 时清 session 并跳转登录页（防重入）。 */
export async function handleUnauthorized(): Promise<void> {
  if (handlingUnauthorized) return;
  handlingUnauthorized = true;
  try {
    const { useAuthStore } = await import('@/store/auth');
    const auth = useAuthStore();
    if (!auth.isAuthenticated) return;
    const { pathname, search, hash } = window.location;
    const redirect = `${pathname}${search}${hash}`;
    await auth.logout({ redirect });
  } finally {
    handlingUnauthorized = false;
  }
}
