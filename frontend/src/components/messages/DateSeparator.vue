<script setup lang="ts">
defineProps<{ label: string }>();
</script>

<template>
  <div class="date-sep">
    <span class="date-label">{{ label }}</span>
  </div>
</template>

<style scoped lang="scss">
.date-sep {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-3);
  width: 100%;
  margin: var(--space-3) 0 var(--space-4);

  &::before,
  &::after {
    content: '';
    flex: 1;
    height: 1px;
    background: var(--color-border);
  }
}

.date-label {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  padding: 2px var(--space-3);
  border-radius: var(--radius-pill);
  border: 1px solid var(--color-border);
  background: var(--color-surface-1);
  box-shadow: var(--shadow-sm);
  font-size: var(--de-font-xs);
  font-weight: 600;
  color: var(--color-text-muted);
  flex-shrink: 0;
}
</style>
