import { onMounted, ref } from 'vue';
import * as workbenchMetaApi from '@/api/workbenchMeta';

const businessDataCached = ref<boolean | null>(null);
let loadPromise: Promise<boolean> | null = null;

async function fetchBusinessDataEnabled(): Promise<boolean> {
  if (businessDataCached.value !== null) {
    return businessDataCached.value;
  }
  if (loadPromise) {
    return loadPromise;
  }
  loadPromise = workbenchMetaApi
    .getWorkbenchCapabilities()
    .then((caps) => {
      businessDataCached.value = caps.businessData;
      return caps.businessData;
    })
    .catch(() => {
      businessDataCached.value = false;
      return false;
    })
    .finally(() => {
      loadPromise = null;
    });
  return loadPromise;
}

export function useWorkbenchCapabilities() {
  const businessDataEnabled = ref(false);
  const loading = ref(true);

  onMounted(async () => {
    loading.value = true;
    businessDataEnabled.value = await fetchBusinessDataEnabled();
    loading.value = false;
  });

  return {
    businessDataEnabled,
    loading,
    refresh: fetchBusinessDataEnabled
  };
}

export { fetchBusinessDataEnabled };
