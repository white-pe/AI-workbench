<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { useAuthStore } from '@/store/auth';
import { fetchCaptcha } from '@/api/auth';
import { APP_BRAND_TITLE } from '@/config/brand';
import linliLogoUrl from '@/assets/linli-logo-blue.png';

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();

const form = reactive({
  username: '',
  password: '',
  code: ''
});

const loading = ref(false);
const captchaEnabled = ref(true);
const captchaUuid = ref('');
const captchaImg = ref('');
const captchaLoading = ref(false);

async function loadCaptcha() {
  captchaLoading.value = true;
  try {
    const result = await fetchCaptcha();
    captchaEnabled.value = result.captchaEnabled !== false;
    captchaUuid.value = result.uuid ?? '';
    captchaImg.value = result.img ? `data:image/gif;base64,${result.img}` : '';
    form.code = '';
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '获取验证码失败');
  } finally {
    captchaLoading.value = false;
  }
}

async function onSubmit() {
  if (!form.username.trim()) {
    ElMessage.warning('请输入用户名');
    return;
  }
  if (!form.password) {
    ElMessage.warning('请输入密码');
    return;
  }
  if (captchaEnabled.value && !form.code.trim()) {
    ElMessage.warning('请输入验证码');
    return;
  }
  loading.value = true;
  try {
    await authStore.login(
      form.username.trim(),
      form.password,
      captchaEnabled.value
        ? { code: form.code.trim(), uuid: captchaUuid.value }
        : undefined
    );
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/';
    await router.replace(redirect);
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '登录失败');
    if (captchaEnabled.value) {
      await loadCaptcha();
    }
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  form.username = authStore.getLastUsername();
  void loadCaptcha();
});
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <header class="login-header">
        <div class="login-logo" aria-hidden="true">
          <img :src="linliLogoUrl" alt="" />
        </div>
        <h1 class="login-title">{{ APP_BRAND_TITLE }}</h1>
        <p class="login-subtitle">登录后继续协作与任务编排</p>
      </header>

      <el-form class="login-form" label-position="top" @submit.prevent="onSubmit">
        <el-form-item label="用户名">
          <el-input
            v-model="form.username"
            placeholder="请输入用户名"
            autocomplete="username"
            size="large"
          />
        </el-form-item>

        <el-form-item label="密码">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            autocomplete="current-password"
            show-password
            size="large"
            @keyup.enter="onSubmit"
          />
        </el-form-item>

        <el-form-item v-if="captchaEnabled" label="验证码">
          <div class="captcha-row">
            <el-input
              v-model="form.code"
              placeholder="请输入验证码"
              autocomplete="off"
              size="large"
              @keyup.enter="onSubmit"
            />
            <button
              type="button"
              class="captcha-img-btn"
              :disabled="captchaLoading"
              title="点击刷新验证码"
              @click="loadCaptcha"
            >
              <img v-if="captchaImg" :src="captchaImg" alt="验证码" class="captcha-img" />
              <span v-else class="captcha-placeholder">{{ captchaLoading ? '加载中' : '刷新' }}</span>
            </button>
          </div>
        </el-form-item>

        <el-button
          type="primary"
          class="login-submit"
          size="large"
          :loading="loading"
          @click="onSubmit"
        >
          登录
        </el-button>
      </el-form>
    </div>
  </div>
</template>

<style scoped lang="scss">
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: var(--de-bg-page);
  background-image: var(--de-bg-page-pattern);
  background-size: var(--de-bg-page-size);
}

.login-card {
  width: min(420px, 100%);
  padding: 36px 32px 32px;
  border-radius: 16px;
  border: 1px solid var(--de-border);
  background: var(--de-bg-elevated);
  box-shadow: 0 12px 40px rgb(15 23 42 / 0.08);
}

.login-header {
  text-align: center;
  margin-bottom: 28px;
}

.login-logo {
  width: 52px;
  height: 52px;
  margin: 0 auto 14px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, var(--de-primary-soft), var(--de-bg-elevated));
  border: 1px solid var(--de-primary-border);
  box-shadow: 0 1px 3px rgb(15 23 42 / 0.06);
  overflow: hidden;

  img {
    width: 72%;
    height: 72%;
    display: block;
    object-fit: contain;
  }
}

.login-title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: var(--de-text);
}

.login-subtitle {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--de-text-secondary);
}

.login-form :deep(.el-form-item__label) {
  font-weight: 600;
  color: var(--de-text);
}

.captcha-row {
  display: flex;
  gap: 10px;
  width: 100%;
}

.captcha-img-btn {
  flex-shrink: 0;
  width: 120px;
  height: 40px;
  padding: 0;
  border: 1px solid var(--de-border);
  border-radius: 8px;
  background: var(--de-surface-1);
  cursor: pointer;
  overflow: hidden;

  &:hover:not(:disabled) {
    border-color: var(--de-primary-border);
  }

  &:disabled {
    cursor: not-allowed;
    opacity: 0.7;
  }
}

.captcha-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.captcha-placeholder {
  font-size: 12px;
  color: var(--de-text-secondary);
}

.login-submit {
  width: 100%;
  margin-top: 8px;
  --el-button-bg-color: var(--de-primary);
  --el-button-border-color: var(--de-primary);
  --el-button-hover-bg-color: var(--de-primary-hover);
  --el-button-hover-border-color: var(--de-primary-hover);
}
</style>
