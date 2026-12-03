import { ApiError } from '@/api/client';
import type { DeScreenshotAccessState } from '@/types/workbench';
import { fetchFileAccessBlob, normalizeFileAccessUrl } from '@/utils/fileAccess';

export function screenshotAccessForPath(
  localPath: string,
  accessMap: Record<string, DeScreenshotAccessState>
): DeScreenshotAccessState | undefined {
  if (accessMap[localPath]) return accessMap[localPath];
  const filename = localPath.split('/').pop() || '';
  for (const [candidatePath, access] of Object.entries(accessMap)) {
    if (candidatePath === localPath || candidatePath.endsWith(`/${filename}`)) {
      return access;
    }
  }
  return undefined;
}

export function canLoadScreenshotPath(
  path: string,
  accessMap: Record<string, DeScreenshotAccessState> = {}
): boolean {
  const mapped = screenshotAccessForPath(path, accessMap);
  return Boolean(mapped?.fileId && mapped?.accessUrl);
}

export function screenshotAccessReadyForOss(
  access: DeScreenshotAccessState | undefined
): boolean {
  return Boolean(
    access?.ossSyncState === 'ready' && access.signedDownloadUrl?.trim()
  );
}

export function resolveBrowserScreenshotUrl(
  localPath: string,
  accessMap: Record<string, DeScreenshotAccessState> = {}
): string | null {
  const mapped = screenshotAccessForPath(localPath, accessMap);
  if (!mapped?.fileId || !mapped.accessUrl) return null;
  return normalizeFileAccessUrl(mapped.accessUrl);
}

export type ScreenshotImageResolve = {
  displayUrl: string;
  revokeOnCleanup: boolean;
  source: 'oss' | 'backend';
};

/** Ingest 后走鉴权后端 access（inline）；OSS ready 后直接用公开 URL。 */
export async function resolveScreenshotImageLoad(
  path: string,
  accessMap: Record<string, DeScreenshotAccessState>
): Promise<ScreenshotImageResolve> {
  const access = screenshotAccessForPath(path, accessMap);
  if (!access?.fileId || !access.accessUrl) {
    throw new Error('截图尚未登记');
  }
  if (screenshotAccessReadyForOss(access)) {
    return {
      displayUrl: access.signedDownloadUrl!.trim(),
      revokeOnCleanup: false,
      source: 'oss'
    };
  }
  const apiUrl = normalizeFileAccessUrl(access.accessUrl);
  const blob = await fetchFileAccessBlob(apiUrl);
  return {
    displayUrl: URL.createObjectURL(blob),
    revokeOnCleanup: true,
    source: 'backend'
  };
}

export async function parseApiError(res: Response): Promise<ApiError> {
  let detail = res.statusText;
  try {
    const body = await res.json();
    detail = body.detail ?? detail;
  } catch {
    /* ignore */
  }
  return new ApiError(detail, res.status);
}
