<script setup lang="ts">
import { computed } from 'vue';
import { ElMessage } from 'element-plus';
import { ApiError } from '@/api/client';
import MarkdownContent from '@/components/shared/MarkdownContent.vue';
import type { DeMessagePlanning } from '@/types/workbench';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';

const props = withDefaults(
  defineProps<{ message: DeMessagePlanning; showConfirm?: boolean }>(),
  { showConfirm: false }
);

const eventStore = useWorkbenchEventStore();
const planItems = computed(() =>
  props.message.planSteps.map((title, index) => ({
    title,
    stepDescription: props.message.stepDescriptions?.[index]?.trim() ?? '',
    assignee: props.message.assignees[index],
    humanMentions: props.message.stepMentions?.[index] ?? []
  }))
);

async function onConfirm() {
  try {
    await eventStore.confirmPlanning();
    ElMessage.success('已确认执行，数字员工开始协作');
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '确认失败';
    ElMessage.error(msg);
  }
}
</script>

<template>
  <section class="planning-section">
    <h3 class="planning-title">任务规划</h3>
    <section class="block">
      <h4>任务描述</h4>
      <MarkdownContent :source="message.description" class="plan-block-body msg-summary--markdown" />
    </section>
    <section class="block">
      <h4>执行计划</h4>
      <ol>
        <li v-for="(item, i) in planItems" :key="i" class="plan-step">
          <MarkdownContent :source="item.title" class="plan-step-title msg-summary--markdown" />
          <span v-if="item.assignee" class="mention mention--agent">@{{ item.assignee }}</span>
          <span
            v-for="name in item.humanMentions"
            :key="`${i}-${name}`"
            class="mention mention--user"
          >@{{ name }}</span>
          <div class="plan-step-desc">
            <span class="plan-step-desc-label">节点任务说明</span>
            <MarkdownContent
              v-if="item.stepDescription"
              :source="item.stepDescription"
              class="plan-step-desc-body msg-summary--markdown"
            />
            <p v-else class="plan-step-desc-empty">未填写节点说明，执行时数字员工可能缺少边界</p>
          </div>
        </li>
      </ol>
    </section>
    <section class="block">
      <h4>风险与安全审查描述</h4>
      <MarkdownContent :source="message.riskReview" class="plan-block-body msg-summary--markdown" />
    </section>
    <footer v-if="showConfirm" class="planning-actions">
      <el-button type="primary" @click="onConfirm">确认执行</el-button>
    </footer>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.planning-section {
  width: 100%;
}

.planning-title {
  margin: 0 0 var(--space-4);
  font-family: var(--font-display);
  font-size: var(--de-font-md);
  font-weight: 700;
  letter-spacing: -0.02em;
}

.block {
  margin-bottom: var(--space-3);

  & + .block {
    margin-top: var(--space-3);
    padding-top: var(--space-3);
    border-top: 1px solid var(--color-border);
  }

  &:last-child {
    margin-bottom: 0;
  }

  h4 {
    @include text-label;
    text-transform: none;
    margin: 0 0 var(--space-2);
  }

  p,
  ol {
    margin: 0;
    font-size: var(--de-font-base);
    line-height: var(--de-leading-relaxed);
    color: var(--color-text);
    overflow-wrap: anywhere;
  }

  ol {
    padding-left: var(--space-5);
  }
}

.plan-block-body,
.plan-step-title {
  white-space: normal;
}

.plan-step-desc {
  margin-top: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--de-radius-sm);
  background: var(--color-surface-muted, rgba(31, 111, 255, 0.04));
}

.plan-step-desc-label {
  display: block;
  margin-bottom: var(--space-1);
  font-size: var(--de-font-xs);
  font-weight: 600;
  color: var(--color-text-secondary);
}

.plan-step-desc-body {
  font-size: var(--de-font-sm);
  line-height: var(--de-leading-relaxed);
}

.plan-step-desc-empty {
  margin: 0;
  font-size: var(--de-font-sm);
  color: var(--color-text-tertiary, var(--color-text-secondary));
  font-style: italic;
}

.plan-step {
  padding-left: 2px;

  & + & {
    margin-top: var(--space-3);
  }

  :deep(.markdown-content) {
    display: inline;
  }

  :deep(.markdown-content > :first-child) {
    display: inline;
    margin: 0;
  }
}

.mention {
  font-weight: 500;
  margin-left: var(--space-2);

  &--agent {
    color: var(--color-text-secondary);
  }

  &--user {
    color: var(--color-primary);
  }
}

.planning-actions {
  margin-top: var(--space-4);
  padding-top: var(--space-3);
  border-top: 1px solid var(--color-border);
}
</style>
