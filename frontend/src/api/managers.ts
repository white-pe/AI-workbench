import { apiFetch } from './client';
import type { DeManagerCatalogItem } from '@/types/workbench';

export function listManagers() {
  return apiFetch<DeManagerCatalogItem[]>('/managers');
}
