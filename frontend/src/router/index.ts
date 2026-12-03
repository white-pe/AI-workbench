import { createRouter, createWebHistory } from 'vue-router';
import { useAuthStore } from '@/store/auth';

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'Login',
      component: () => import('@/views/login/index.vue'),
      meta: { public: true }
    },
    {
      path: '/',
      component: () => import('@/layouts/AppShell.vue'),
      children: [
        {
          path: '',
          name: 'TaskGuide',
          component: () => import('@/views/task-guide/index.vue'),
          meta: { fullWidthMain: true }
        },
        {
          path: 'workbench',
          redirect: { name: 'TaskGuide' }
        },
        {
          path: 'workbench/:id',
          name: 'Workbench',
          component: () => import('@/views/workbench/index.vue')
        },
        {
          path: 'dashboard',
          name: 'Dashboard',
          component: () => import('@/views/dashboard/index.vue')
        },
        {
          path: 'data-sources',
          name: 'DataSources',
          component: () => import('@/views/data-sources/index.vue')
        },
        {
          path: 'data-sources/new',
          name: 'DataSourceNew',
          component: () => import('@/views/data-sources/editor.vue')
        },
        {
          path: 'data-sources/:id',
          name: 'DataSourceDetail',
          component: () => import('@/views/data-sources/editor.vue')
        }
      ]
    }
  ]
});

router.beforeEach(async (to) => {
  const authStore = useAuthStore();
  if (!authStore.restored) {
    await authStore.restoreSession();
  }

  if (to.meta.public) {
    if (to.name === 'Login' && authStore.isAuthenticated) {
      return { path: '/' };
    }
    return true;
  }

  if (!authStore.isAuthenticated) {
    return { name: 'Login', query: { redirect: to.fullPath } };
  }

  return true;
});

export default router;
