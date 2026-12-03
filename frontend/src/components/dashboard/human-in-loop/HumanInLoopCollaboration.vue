<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardHumanInLoopCollaborationStats } from '@/types/dashboard';
import { formatHumanInLoopAverage } from '@/utils/dashboardHumanInLoop';

const props = defineProps<{
  collaboration: DeDashboardHumanInLoopCollaborationStats;
  scopeEventCount: number;
}>();

const cards = computed(() => [
  {
    key: 'collaborators',
    label: '独立协作者人数',
    value: props.collaboration.distinctCollaboratorUsers,
    hint: '协作者表去重 user_id',
    tone: 'primary' as const
  },
  {
    key: 'avg',
    label: '平均每任务协作者',
    value: formatHumanInLoopAverage(props.collaboration.averageCollaboratorsPerEvent),
    hint: `可见任务 ${props.scopeEventCount} 个`,
    tone: undefined
  },
  {
    key: 'mentions',
    label: '@提及人类消息',
    value: props.collaboration.userMentionMessageCount,
    hint: '用户与 Agent 消息',
    tone: undefined
  }
]);
</script>

<template>
  <div class="digital-workers-context digital-workers-collab-summary hitl-collab-summary">
    <article
      v-for="card in cards"
      :key="card.key"
      class="dashboard-metric-tile"
      :class="{ 'dashboard-metric-tile--tone-primary': card.tone === 'primary' }"
    >
      <span class="dashboard-metric-tile__label">{{ card.label }}</span>
      <span class="dashboard-metric-tile__value">{{ card.value }}</span>
      <span v-if="card.hint" class="dashboard-metric-tile__hint">{{ card.hint }}</span>
    </article>
  </div>
</template>

<style scoped lang="scss">
.hitl-collab-summary {
  margin-bottom: 0;
}
</style>
