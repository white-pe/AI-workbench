<script setup lang="ts">
import { watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import WorkbenchShell from '@/components/workbench/WorkbenchShell.vue';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import { useWorkbenchUiStore } from '@/store/workbenchUi';

const route = useRoute();
const router = useRouter();
const eventStore = useWorkbenchEventStore();
const ui = useWorkbenchUiStore();

watch(
  () => route.params.id,
  async (id, prevId) => {
    const raw = typeof id === 'string' ? id : Array.isArray(id) ? id[0] : '';
    if (!raw) return;
    const prevRaw =
      typeof prevId === 'string' ? prevId : Array.isArray(prevId) ? prevId[0] : '';
    const found = eventStore.events.some((e) => e.id === raw);
    if (found) {
      await eventStore.setCurrentEventId(raw);
    } else {
      try {
        await eventStore.fetchEventDetail(raw);
        await eventStore.setCurrentEventId(raw);
      } catch {
        const fallbackId = eventStore.events[0]?.id;
        if (fallbackId) {
          void router.replace({ name: 'Workbench', params: { id: fallbackId } });
        } else {
          void router.replace({ name: 'TaskGuide' });
        }
        return;
      }
    }
    if (raw !== prevRaw) {
      ui.resetSessionRightPanel();
    }
  },
  { immediate: true }
);
</script>

<template>
  <WorkbenchShell class="de-col-full" />
</template>
