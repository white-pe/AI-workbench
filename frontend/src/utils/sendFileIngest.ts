import type { FileIngestPayload } from '@/api/sse';
import type {
  DeFileExt,
  DeFileItem,
  DeMessage,
  DeMessageAgent,
  DeScreenshotAccessEntry,
  DeScreenshotAccessState,
  DeSendFileIngestState
} from '@/types/workbench';
import { BROWSER_SCREENSHOT_DESCRIPTION } from '@/utils/fileAccess';
import {
  sendFileArtifactHintsFromToolParts,
  type SendFileArtifactHint
} from '@/utils/sendFileArtifacts';

export function isScreenshotIngestFile(file: DeFileItem): boolean {
  return file.description === BROWSER_SCREENSHOT_DESCRIPTION;
}

const KNOWN_FILE_EXTS: DeFileExt[] = ['doc', 'pdf', 'ppt', 'xls', 'txt'];

function normalizeFileExt(raw: string): DeFileExt {
  const lower = raw.toLowerCase();
  return KNOWN_FILE_EXTS.includes(lower as DeFileExt) ? (lower as DeFileExt) : 'doc';
}

export function shouldMergeIngestedFileIntoDetail(file: DeFileItem): boolean {
  return !isScreenshotIngestFile(file);
}

export function isWorkspaceScreenshotImagePath(path: string): boolean {
  return /\/\.copaw\/workspaces\/[^\s"'`<>]+\.(?:gif|jpe?g|png|webp)$/i.test(path);
}

export function isBrowserScreenshotArtifactRef(artifactRef: string): boolean {
  const path = workspacePathFromArtifactRef(artifactRef);
  if (!path) return false;
  return path.includes('/browser/screenshots/') || isWorkspaceScreenshotImagePath(path);
}

export type ScreenshotAccessEntry = DeScreenshotAccessState & { path: string };

export function buildScreenshotAccessFromIngest(
  payload: FileIngestPayload,
  file?: DeFileItem
): ScreenshotAccessEntry | null {
  const path = workspacePathFromArtifactRef(payload.artifactRef);
  if (!path || !file?.id) return null;
  const accessUrl = file.accessUrl ?? payload.accessUrl;
  if (!accessUrl) return null;
  return {
    path,
    accessUrl,
    fileId: file.id,
    ossSyncState: file.ossSyncState ?? 'pending',
    signedDownloadUrl: file.signedDownloadUrl ?? null
  };
}

export type FileIngestDetailApplyResult = {
  files: DeFileItem[];
  mergedIntoDetail: boolean;
  screenshotAccess: ScreenshotAccessEntry | null;
};

export function isScreenshotAccessArtifact(file: DeFileItem): boolean {
  if (isScreenshotIngestFile(file)) return true;
  if (!file.artifactRef) return false;
  return isBrowserScreenshotArtifactRef(file.artifactRef);
}

export function applyFileIngestedToDetail(
  files: DeFileItem[],
  payload: FileIngestPayload
): FileIngestDetailApplyResult | null {
  const file = payload.file;
  if (!file) return null;
  if (isScreenshotIngestFile(file)) {
    return {
      files,
      mergedIntoDetail: false,
      screenshotAccess: buildScreenshotAccessFromIngest(payload, file)
    };
  }
  const screenshotAccess = isScreenshotAccessArtifact(file)
    ? buildScreenshotAccessFromIngest(payload, file)
    : null;
  return {
    files: mergeIngestedFile(files, file),
    mergedIntoDetail: true,
    screenshotAccess
  };
}

/** Mirror backend browser_screenshot_path_candidates for stream path variants. */
export function browserScreenshotPathCandidates(localPath: string): string[] {
  const trimmed = localPath.trim();
  if (!trimmed) return [];
  const parts = trimmed.split('/').filter((segment) => segment.length > 0);
  const normalizedPath = trimmed.startsWith('/') ? trimmed : `/${parts.join('/')}`;
  const candidates = [normalizedPath];

  const hasBrowserScreenshots = parts.some(
    (part, index) => part === 'browser' && parts[index + 1] === 'screenshots'
  );
  if (!hasBrowserScreenshots) return candidates;

  for (let index = 0; index < parts.length - 2; index += 1) {
    if (parts[index] === 'browser' && parts[index + 1] === 'browser' && parts[index + 2] === 'screenshots') {
      const collapsed = `/${[...parts.slice(0, index + 1), ...parts.slice(index + 3)].join('/')}`;
      candidates.push(collapsed);
    }
  }

  for (let index = 0; index < parts.length - 1; index += 1) {
    if (parts[index] === 'browser' && parts[index + 1] === 'screenshots') {
      if (index > 0 && parts[index - 1] === 'browser') continue;
      const expanded = `/${[...parts.slice(0, index + 1), 'browser', ...parts.slice(index + 1)].join('/')}`;
      candidates.push(expanded);
    }
  }

  return [...new Set(candidates)];
}

export function upsertScreenshotAccessMap(
  current: Record<string, DeScreenshotAccessState>,
  entry: ScreenshotAccessEntry | null
): Record<string, DeScreenshotAccessState> {
  if (!entry?.fileId || !entry.accessUrl) return current;
  const access: DeScreenshotAccessState = {
    accessUrl: entry.accessUrl,
    fileId: entry.fileId,
    ossSyncState: entry.ossSyncState ?? null,
    signedDownloadUrl: entry.signedDownloadUrl ?? null
  };
  let next = { ...current };
  for (const path of browserScreenshotPathCandidates(entry.path)) {
    next = { ...next, [path]: access };
  }
  return next;
}

export function hydrateScreenshotAccessMap(
  current: Record<string, DeScreenshotAccessState>,
  entries: DeScreenshotAccessEntry[]
): Record<string, DeScreenshotAccessState> {
  return entries.reduce(
    (map, entry) =>
      upsertScreenshotAccessMap(map, entry),
    { ...current }
  );
}

export function sendFileIngestKey(eventId: string, artifactRef: string): string {
  return `${eventId}:${artifactRef}`;
}

export function sendFileIngestFallbackKey(
  eventId: string,
  messageId: string,
  name: string
): string {
  return `${eventId}:${messageId}:name:${name}`;
}

export function resolveSendFileIngestKey(
  eventId: string,
  messageId: string,
  artifactRef: string | null,
  name: string
): string {
  if (artifactRef) return sendFileIngestKey(eventId, artifactRef);
  return sendFileIngestFallbackKey(eventId, messageId, name);
}

export function ingestStateFromPayload(payload: FileIngestPayload): DeSendFileIngestState {
  return {
    status: 'loading',
    eventId: payload.eventId,
    messageId: payload.messageId,
    artifactRef: payload.artifactRef,
    name: payload.name,
    mimeType: payload.mimeType,
    toolCallId: payload.toolCallId,
    partId: payload.partId,
    accessUrl: payload.accessUrl
  };
}

export function workspacePathFromArtifactRef(artifactRef: string): string | null {
  return artifactRef.startsWith('local:') ? artifactRef.slice('local:'.length) : null;
}

export function mergeIngestedFile(files: DeFileItem[], file: DeFileItem): DeFileItem[] {
  const index = files.findIndex(
    (item) =>
      item.id === file.id ||
      (file.artifactRef && item.artifactRef === file.artifactRef) ||
      (item.source === 'artifact' && item.name === file.name && file.name)
  );
  if (index >= 0) {
    const next = [...files];
    next[index] = file;
    return next;
  }
  return [...files, file];
}

export function lookupScreenshotAccessForHint(
  hint: SendFileArtifactHint,
  accessByPath: Record<string, DeScreenshotAccessState>
): DeScreenshotAccessState | undefined {
  const path = hint.artifactRef ? workspacePathFromArtifactRef(hint.artifactRef) : null;
  if (path && accessByPath[path]) return accessByPath[path];
  for (const [candidatePath, access] of Object.entries(accessByPath)) {
    if (path && (candidatePath === path || candidatePath.endsWith(`/${hint.name}`))) {
      return access;
    }
    if (!path && candidatePath.endsWith(`/${hint.name}`)) {
      return access;
    }
  }
  return undefined;
}

export function fileItemFromScreenshotAccess(
  hint: SendFileArtifactHint,
  access: DeScreenshotAccessState
): DeFileItem | null {
  if (!access.fileId || !access.accessUrl) return null;
  const dot = hint.name.lastIndexOf('.');
  const ext = normalizeFileExt(dot > 0 ? hint.name.slice(dot + 1) : 'png');
  return {
    id: access.fileId,
    name: hint.name,
    who: 'Agent',
    when: '',
    size: '',
    ext,
    source: 'artifact',
    artifactRef: hint.artifactRef ?? undefined,
    accessUrl: access.accessUrl
  };
}

function sendFileHintsFromMessages(messages: DeMessage[]): SendFileArtifactHint[] {
  const hints: SendFileArtifactHint[] = [];
  const seen = new Set<string>();
  for (const message of messages) {
    if (message.kind !== 'agent') continue;
    const agent = message as DeMessageAgent;
    const parts = agent.streamParts ?? [];
    for (let index = 0; index < parts.length; index += 1) {
      const part = parts[index];
      if (part.toolName !== 'send_file_to_user' || part.type !== 'tool_result' || part.status !== 'done') {
        continue;
      }
      const toolCall = parts.find(
        (candidate) =>
          candidate.type === 'tool_call' &&
          candidate.toolCallId &&
          candidate.toolCallId === part.toolCallId
      );
      for (const hint of sendFileArtifactHintsFromToolParts(toolCall, part)) {
        const dedupeKey = hint.artifactRef ?? `name:${hint.name}`;
        if (seen.has(dedupeKey)) continue;
        seen.add(dedupeKey);
        hints.push(hint);
      }
    }
  }
  return hints;
}

/** Cold-start: merge send_file-delivered browser screenshots into human-visible files. */
export function mergeDeliveredScreenshotFilesFromMessages(
  files: DeFileItem[],
  messages: DeMessage[],
  screenshotAccess: DeScreenshotAccessEntry[]
): DeFileItem[] {
  const accessByPath = hydrateScreenshotAccessMap({}, screenshotAccess);
  const hints = sendFileHintsFromMessages(messages);
  if (!hints.length) return files;

  let merged = [...files];
  for (const hint of hints) {
    const access = lookupScreenshotAccessForHint(hint, accessByPath);
    if (!access) continue;
    const already = merged.some(
      (file) =>
        file.id === access.fileId ||
        (hint.artifactRef && file.artifactRef === hint.artifactRef) ||
        (file.source === 'artifact' && file.name === hint.name)
    );
    if (already) continue;
    const file = fileItemFromScreenshotAccess(hint, access);
    if (file) merged = mergeIngestedFile(merged, file);
  }
  return merged;
}

export function pruneDoneIngestStatesForEvent(
  states: Record<string, DeSendFileIngestState>,
  eventId: string,
  files: DeFileItem[]
): Record<string, DeSendFileIngestState> {
  const next: Record<string, DeSendFileIngestState> = { ...states };
  for (const [key, state] of Object.entries(next)) {
    if (state.eventId !== eventId || state.status !== 'done') continue;
    const hasFile = files.some(
      (file) =>
        (state.artifactRef && file.artifactRef === state.artifactRef) ||
        (file.source === 'artifact' && file.name === state.name)
    );
    if (hasFile) delete next[key];
  }
  return next;
}
