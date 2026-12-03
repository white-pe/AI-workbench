import { apiFetch } from './client';
import type { DeAgentCatalogItem } from '@/types/workbench';

export function listAgents() {
  return apiFetch<DeAgentCatalogItem[]>('/agents');
}
