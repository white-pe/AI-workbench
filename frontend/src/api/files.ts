import type { DeFileItem, DeScreenshotAccessEntry, DeTextFilePreview } from '@/types/workbench';
import {
  fetchFileAccessBlob,
  fileAccessUrlById,
  isHumanVisibleFile,
  resolveFileAccessUrl
} from '@/utils/fileAccess';
import { ApiError, apiFetch } from './client';
import { buildAuthHeaders } from '@/utils/authHeaders';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';

async function parseApiError(res: Response): Promise<ApiError> {
  let detail = res.statusText;
  try {
    const body = await res.json();
    detail = body.detail ?? detail;
  } catch {
    /* ignore */
  }
  return new ApiError(detail, res.status);
}

function parseXhrError(xhr: XMLHttpRequest): ApiError {
  let detail = xhr.statusText || '上传失败';
  try {
    const body = JSON.parse(xhr.responseText) as { detail?: string };
    detail = body.detail ?? detail;
  } catch {
    /* ignore */
  }
  return new ApiError(detail, xhr.status || 0);
}

export function listFiles(eventId: string): Promise<DeFileItem[]> {
  return apiFetch<DeFileItem[]>(`/events/${eventId}/files`);
}

export function listScreenshotAccess(eventId: string): Promise<DeScreenshotAccessEntry[]> {
  return apiFetch<DeScreenshotAccessEntry[]>(`/events/${eventId}/files/screenshot-access`);
}

export function listStagedFiles(eventId: string): Promise<DeFileItem[]> {
  return apiFetch<DeFileItem[]>(`/events/${eventId}/files/staged`);
}

export async function uploadFile(eventId: string, file: File): Promise<DeFileItem> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API_BASE}/events/${eventId}/files`, {
    method: 'POST',
    body: form,
    headers: buildAuthHeaders()
  });
  if (!res.ok) {
    throw await parseApiError(res);
  }
  return res.json() as Promise<DeFileItem>;
}

export function uploadStagedFile(
  eventId: string,
  file: File,
  onProgress?: (percent: number) => void
): Promise<DeFileItem> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const form = new FormData();
    form.append('file', file);
    const url = `${API_BASE}/events/${eventId}/files/staged`;

    xhr.upload.addEventListener('progress', (event) => {
      if (!event.lengthComputable || !onProgress) return;
      onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)));
    });

    xhr.addEventListener('load', () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as DeFileItem);
        } catch {
          reject(new ApiError('上传响应解析失败', xhr.status));
        }
        return;
      }
      reject(parseXhrError(xhr));
    });

    xhr.addEventListener('error', () => {
      reject(new ApiError('网络错误，上传失败', 0));
    });

    xhr.addEventListener('abort', () => {
      reject(new ApiError('上传已取消', 0));
    });

    xhr.open('POST', url);
    const headers = buildAuthHeaders();
    for (const [key, value] of Object.entries(headers)) {
      xhr.setRequestHeader(key, value);
    }
    xhr.send(form);
  });
}

export function commitStagedFiles(eventId: string, fileIds: string[]): Promise<DeFileItem[]> {
  return apiFetch<DeFileItem[]>(`/events/${eventId}/files/commit`, {
    method: 'POST',
    body: JSON.stringify({ fileIds })
  });
}

export function deleteStagedFile(eventId: string, fileId: string): Promise<void> {
  return apiFetch<void>(`/events/${eventId}/files/staged/${fileId}`, {
    method: 'DELETE'
  });
}

export async function downloadFile(eventId: string, file: DeFileItem): Promise<void> {
  const url = `${resolveFileAccessUrl(eventId, file)}?disposition=attachment`;
  const blob = await fetchFileAccessBlob(url);
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = file.name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export async function previewTextFile(eventId: string, fileId: string): Promise<DeTextFilePreview> {
  const res = await fetch(fileAccessUrlById(eventId, fileId), {
    headers: buildAuthHeaders()
  });
  if (!res.ok) {
    throw await parseApiError(res);
  }
  const contentType = res.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    return res.json() as Promise<DeTextFilePreview>;
  }
  const text = await res.text();
  return { name: fileId, mimeType: 'text/plain', content: text };
}

export async function previewImageFile(eventId: string, file: DeFileItem): Promise<string> {
  const url = resolveFileAccessUrl(eventId, file);
  const blob = await fetchFileAccessBlob(url);
  return URL.createObjectURL(blob);
}

export async function previewPdfFile(eventId: string, fileId: string): Promise<string> {
  const blob = await fetchFileAccessBlob(fileAccessUrlById(eventId, fileId));
  return URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }));
}

export function filterHumanVisibleFiles(files: DeFileItem[]): DeFileItem[] {
  return files.filter(isHumanVisibleFile);
}
