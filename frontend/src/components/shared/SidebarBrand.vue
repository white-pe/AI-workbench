<script setup lang="ts">
import linliLogoUrl from '@/assets/linli-logo-blue.png';
import { APP_BRAND_TITLE } from '@/config/brand';

withDefaults(
  defineProps<{
    compact?: boolean;
  }>(),
  { compact: false }
);
</script>

<template>
  <div class="sidebar-brand" :class="{ compact }">
    <span class="logo">
      <img :src="linliLogoUrl" alt="" />
    </span>
    <span class="brand-title">{{ APP_BRAND_TITLE }}</span>
  </div>
</template>

<style scoped lang="scss">
.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  min-width: 0;

  &.compact {
    gap: 8px;

    .logo {
      width: 28px;
      height: 28px;
    }

    .brand-title {
      font-size: 14px;
    }
  }
}

.logo {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border-radius: var(--radius-md);
  background: linear-gradient(145deg, var(--color-primary-soft), var(--color-bg-elevated));
  border: 1px solid var(--color-primary-border);
  box-shadow: var(--shadow-sm);
  overflow: hidden;

  img {
    width: 72%;
    height: 72%;
    display: block;
    object-fit: contain;
  }
}

.brand-title {
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 700;
  line-height: 1.3;
  white-space: nowrap;
  color: var(--color-text);
  letter-spacing: -0.01em;
}
</style>
