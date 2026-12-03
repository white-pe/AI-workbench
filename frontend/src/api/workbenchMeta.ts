import { apiFetch } from './client';

export interface DeWorkbenchCapabilities {
  businessData: boolean;
}

export function getWorkbenchCapabilities() {
  return apiFetch<DeWorkbenchCapabilities>('/workbench/capabilities');
}
