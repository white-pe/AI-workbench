<script setup lang="ts">
import { computed } from 'vue';
import type { DeMember, DeMessageMention } from '@/types/workbench';
import { renderMarkdownToHtml } from '@/utils/renderMarkdown';
import { renderMarkdownWithMentions } from '@/utils/renderMarkdownWithMentions';

const props = defineProps<{
  source: string;
  mentions?: DeMessageMention[];
  members?: DeMember[];
  /** When true, single line breaks in source become `<br>` (GFM breaks). */
  preserveLineBreaks?: boolean;
}>();

const html = computed(() => {
  const markdownOptions = props.preserveLineBreaks ? { breaks: true } : undefined;
  if (props.mentions?.length || props.members?.length) {
    return renderMarkdownWithMentions(props.source, props.mentions, props.members, markdownOptions);
  }
  return renderMarkdownToHtml(props.source, markdownOptions);
});
</script>

<template>
  <div
    v-if="html"
    class="markdown-content"
    v-html="html"
  />
</template>
