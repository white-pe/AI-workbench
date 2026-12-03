<script setup lang="ts">
import { computed, ref } from 'vue';
import { ElMessage } from 'element-plus';
import {
  MoreFilled,
  QuestionFilled,
  Setting,
  SwitchButton
} from '@element-plus/icons-vue';
import { useAuthStore } from '@/store/auth';
import { useNotificationStore } from '@/store/notification';

const menuVisible = ref(false);
const settingsVisible = ref(false);
const saving = ref(false);
const authStore = useAuthStore();
const notificationStore = useNotificationStore();

const displayName = computed(
  () => authStore.nickName || notificationStore.settings?.nickName || '默认用户'
);
const notifyEmailEnabled = computed({
  get: () => Boolean(notificationStore.settings?.notifyEmailEnabled),
  set: async (value: boolean) => {
    saving.value = true;
    try {
      await notificationStore.updateSettings({ notifyEmailEnabled: value });
      ElMessage.success('通知设置已更新');
    } finally {
      saving.value = false;
    }
  }
});

const notifyCollabEmailEnabled = computed({
  get: () => Boolean(notificationStore.settings?.notifyCollabEmailEnabled),
  set: async (value: boolean) => {
    saving.value = true;
    try {
      await notificationStore.updateSettings({ notifyCollabEmailEnabled: value });
      ElMessage.success('通知设置已更新');
    } finally {
      saving.value = false;
    }
  }
});

function closeMenu() {
  menuVisible.value = false;
}

function onSettings() {
  closeMenu();
  settingsVisible.value = true;
}

function onHelp() {
  closeMenu();
  ElMessage.info('帮助与反馈（演示）');
}

async function onLogout() {
  closeMenu();
  try {
    await authStore.logout();
    ElMessage.success('已退出登录');
  } catch {
    ElMessage.error('退出登录失败');
  }
}
</script>

<template>
  <footer class="user-footer">
    <el-popover
      v-model:visible="menuVisible"
      placement="top-start"
      :width="200"
      trigger="click"
      :show-arrow="false"
      :offset="8"
      popper-class="sidebar-user-menu-popper"
    >
      <template #reference>
        <button type="button" class="user-bar" :class="{ 'user-bar--open': menuVisible }">
          <el-avatar class="user-avatar" :size="28">{{ displayName.slice(0, 1) }}</el-avatar>
          <span class="user-name">{{ displayName }}</span>
          <el-icon class="user-more" :size="16"><MoreFilled /></el-icon>
        </button>
      </template>

      <ul class="user-menu" role="menu">
        <li role="none">
          <button type="button" class="user-menu-item" role="menuitem" @click="onSettings">
            <el-icon class="menu-icon"><Setting /></el-icon>
            <span>系统设置</span>
          </button>
        </li>
        <li role="none">
          <button type="button" class="user-menu-item" role="menuitem" @click="onHelp">
            <el-icon class="menu-icon"><QuestionFilled /></el-icon>
            <span>帮助与反馈</span>
          </button>
        </li>
        <li role="none">
          <button type="button" class="user-menu-item user-menu-item--danger" role="menuitem" @click="onLogout">
            <el-icon class="menu-icon"><SwitchButton /></el-icon>
            <span>退出登录</span>
          </button>
        </li>
      </ul>
    </el-popover>

    <el-dialog v-model="settingsVisible" title="通知设置" width="440px">
      <div class="setting-row">
        <div class="setting-text">
          <div class="setting-title">人工确认邮件</div>
          <p class="setting-desc">流程节点需要您确认时发送邮件。</p>
        </div>
        <el-switch v-model="notifyEmailEnabled" :loading="saving" />
      </div>
      <div class="setting-row setting-row--spaced">
        <div class="setting-text">
          <div class="setting-title">协作邀请邮件</div>
          <p class="setting-desc">被邀请加入新任务会话时发送邮件。</p>
        </div>
        <el-switch v-model="notifyCollabEmailEnabled" :loading="saving" />
      </div>
    </el-dialog>
  </footer>
</template>

<style scoped lang="scss">
.user-footer {
  flex-shrink: 0;
  margin-top: auto;
  padding-top: var(--space-3);
  border-top: 1px solid var(--color-border);
}

.user-bar {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid transparent;
  border-radius: var(--radius-lg);
  background: transparent;
  cursor: pointer;
  text-align: left;
  color: inherit;
  transition:
    background var(--de-transition-base),
    border-color var(--de-transition-base);

  &:hover,
  &--open {
    background: var(--color-bg-elevated);
    border-color: var(--color-border);
  }
}

.user-avatar {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 700;
  color: var(--color-primary);
  background: var(--color-primary-soft);
  border: 1px solid var(--color-primary-border);
}

.user-name {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-more {
  flex-shrink: 0;
  color: var(--color-text-secondary);
}

.setting-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;

  &--spaced {
    margin-top: 20px;
  }
}

.setting-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--de-text);
}

.setting-desc {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--de-text-secondary);
}
</style>

<style lang="scss">
.sidebar-user-menu-popper.el-popover.el-popper {
  padding: 6px;
  border: 1px solid var(--de-border);
  border-radius: var(--de-radius-lg);
  box-shadow: 0 4px 16px rgb(0 0 0 / 0.08);
}

.sidebar-user-menu-popper .user-menu {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sidebar-user-menu-popper .user-menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border: none;
  border-radius: var(--de-radius-md);
  background: transparent;
  cursor: pointer;
  font-size: 13px;
  font-weight: 500;
  color: var(--de-text);
  text-align: left;

  &:hover {
    background: var(--de-bg-page);
  }

  &--danger:hover {
    color: var(--de-danger);
    background: var(--de-danger-bg);
  }
}

.sidebar-user-menu-popper .menu-icon {
  font-size: 16px;
  color: var(--de-text-secondary);
}

.sidebar-user-menu-popper .user-menu-item--danger:hover .menu-icon {
  color: var(--de-danger);
}
</style>
