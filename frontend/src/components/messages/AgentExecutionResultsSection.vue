<script setup lang="ts">
import { computed } from 'vue';
import type { DeAgentResultPayload } from '@/types/workbench';
import {
  asAgentResultPayload,
  buildStructuredDataSections
} from '@/utils/workbenchDisplay';

const props = defineProps<{
  payload: DeAgentResultPayload | Record<string, unknown> | undefined;
  parseStatus?: string;
}>();

const protocol = computed(() => asAgentResultPayload(props.payload));
const sectionsResult = computed(() =>
  buildStructuredDataSections(protocol.value?.structuredData)
);
const sections = computed(() => sectionsResult.value.sections);
const truncated = computed(() => sectionsResult.value.truncated);
</script>

<template>
  <section
    v-if="parseStatus === 'parsed' && sections.length"
    class="execution-results-section"
  >
    <h3 class="execution-results-title">执行结果</h3>
    <div class="execution-results-body msg-nested-scroll">
      <section v-for="section in sections" :key="section.key" class="block">
        <h4>{{ section.title }}</h4>
        <dl class="kv-list">
          <div v-for="line in section.lines" :key="`${section.key}-${line.label}`" class="kv-row">
            <dt>{{ line.label }}</dt>
            <dd>{{ line.value }}</dd>
          </div>
        </dl>
      </section>
      <p v-if="truncated" class="execution-results-truncated-hint">
        内容过长已截断展示，完整数据见右栏文件或节点详情。
      </p>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.execution-results-section {
  width: 100%;
  margin-top: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
}

.execution-results-title {
  margin: 0 0 var(--space-3);
  font-family: var(--font-display);
  font-size: var(--de-font-md);
  font-weight: 700;
  letter-spacing: -0.02em;
}

.execution-results-body {
  max-height: min(360px, 42vh);
  padding-right: 2px;
}

.execution-results-truncated-hint {
  margin: var(--space-3) 0 0;
  font-size: var(--de-font-xs);
  line-height: var(--de-leading-normal);
  color: var(--color-text-secondary);
}

.block {
  margin-bottom: var(--space-4);

  &:last-child {
    margin-bottom: 0;
  }

  h4 {
    @include text-label;
    text-transform: none;
    margin: 0 0 var(--space-2);
  }
}

.kv-list {
  margin: 0;
  display: grid;
  gap: 6px;
}

.kv-row {
  display: grid;
  grid-template-columns: minmax(80px, 34%) 1fr;
  gap: 8px;
  font-size: var(--de-font-base);
  line-height: var(--de-leading-relaxed);
  min-width: 0;

  dt {
    margin: 0;
    color: var(--color-text-secondary);
    word-break: break-word;
  }

  dd {
    margin: 0;
    color: var(--color-text);
    word-break: break-word;
    overflow-wrap: anywhere;
  }
}
</style>
