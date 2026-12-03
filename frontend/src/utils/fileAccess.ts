import type { DeFileItem } from '@/types/workbench';
import { buildAuthHeaders } from '@/utils/authHeaders';

export function resolveApiPathPrefix(baseUrl?: string): string {
  const normalized = (baseUrl ?? import.meta.env.VITE_API_BASE_URL ?? '/api/v1').replace(/\/$/, '');
  return normalized || '/api/v1';
}

export const BROWSER_SCREENSHOT_DESCRIPTION = 'browser_screenshot';

function apiBase(): string {
  return resolveApiPathPrefix();
}

/** Rewrite backend-internal absolute access URLs to same-origin paths (Vite proxy in dev). */
export function normalizeFileAccessUrl(url: string, apiPrefix = resolveApiPathPrefix()): string {
  if (!url || url.startsWith('/')) return url;
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return url;
    if (parsed.hostname !== 'localhost' && parsed.hostname !== '127.0.0.1') return url;
    const legacyPrefix = '/api/v1';
    for (const prefix of [apiPrefix, legacyPrefix]) {
      const prefixIndex = parsed.pathname.indexOf(prefix);
      if (prefixIndex < 0) continue;
      const suffix = parsed.pathname.slice(prefixIndex + prefix.length);
      return `${apiPrefix}${suffix}${parsed.search}`;
    }
    return url;
  } catch {
    return url;
  }
}

export function isBrowserScreenshotFile(file: DeFileItem): boolean {
  return file.description === BROWSER_SCREENSHOT_DESCRIPTION;
}

export function isHumanVisibleFile(file: DeFileItem): boolean {
  return !isBrowserScreenshotFile(file);
}

export function fileAccessUrlById(eventId: string, fileId: string, disposition?: 'inline' | 'attachment'): string {
  const base = `${apiBase()}/events/${encodeURIComponent(eventId)}/files/${encodeURIComponent(fileId)}/access`;
  if (!disposition) return base;
  return `${base}?disposition=${disposition}`;
}

export function fileAccessUrlByArtifactRef(eventId: string, artifactRef: string): string {
  const params = new URLSearchParams({ artifactRef });
  return `${apiBase()}/events/${encodeURIComponent(eventId)}/files/access?${params}`;
}

export function fileAccessUrlByPath(eventId: string, path: string): string {
  const params = new URLSearchParams({ path });
  return `${apiBase()}/events/${encodeURIComponent(eventId)}/files/access?${params}`;
}

export function resolveFileAccessUrl(eventId: string, file: DeFileItem): string {
  const raw = file.accessUrl ?? fileAccessUrlById(eventId, file.id);
  return normalizeFileAccessUrl(raw);
}

export function resolveArtifactAccessUrl(eventId: string, artifactRef: string): string {
  return fileAccessUrlByArtifactRef(eventId, artifactRef);
}

export async function fetchFileAccessBlob(url: string): Promise<Blob> {
  const normalized = normalizeFileAccessUrl(url);
  const headers: Record<string, string> = {};
  if (!isExternalPublicFileUrl(normalized)) {
    Object.assign(headers, buildAuthHeaders());
  }
  const res = await fetch(normalized, {
    headers,
    redirect: 'follow'
  });
  if (!res.ok) {
    throw new Error(res.statusText || '文件访问失败');
  }
  return res.blob();
}

/** OSS and other cross-origin public file URLs must not send workbench auth headers. */
export function isExternalPublicFileUrl(url: string): boolean {
  if (!url || url.startsWith('/')) return false;
  try {
    const parsed = new URL(url, typeof window !== 'undefined' ? window.location.origin : 'http://localhost');
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return false;
    const host = parsed.hostname.toLowerCase();
    if (host.endsWith('.aliyuncs.com')) return true;
    if (typeof window !== 'undefined' && parsed.origin !== window.location.origin) return true;
    return false;
  } catch {
    return false;
  }
}
