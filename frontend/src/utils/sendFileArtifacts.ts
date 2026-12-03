import type { DeStreamPart } from '@/types/workbench';

function normalizePathString(value: string): string {
  return value.trim().replace(/\\/g, '/');
}

function localPathFromFileUrl(url: string): string | null {
  const trimmed = url.trim();
  if (!trimmed.toLowerCase().startsWith('file://')) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'file:') return null;
    const path = decodeURIComponent(parsed.pathname);
    return path ? normalizePathString(path) : null;
  } catch {
    return null;
  }
}

function fileNameFromPath(path: string): string {
  const segments = path.split('/').filter(Boolean);
  return segments[segments.length - 1] ?? path;
}

export function iterSendFilePayloadCandidates(payload: unknown): unknown[] {
  if (payload == null) return [];
  if (typeof payload === 'string') {
    const stripped = payload.trim();
    if (!stripped) return [];
    try {
      return iterSendFilePayloadCandidates(JSON.parse(stripped) as unknown);
    } catch {
      return [];
    }
  }
  if (Array.isArray(payload)) {
    return payload.flatMap((item) => iterSendFilePayloadCandidates(item));
  }
  if (typeof payload === 'object') {
    const record = payload as Record<string, unknown>;
    const candidates: unknown[] = [record];
    const content = record.content;
    if (Array.isArray(content)) {
      candidates.push(...content.flatMap((item) => iterSendFilePayloadCandidates(item)));
    }
    return candidates;
  }
  return [];
}

export function extractSendFileNameFromBlock(obj: unknown): string | null {
  if (!obj || typeof obj !== 'object') return null;
  const record = obj as Record<string, unknown>;

  if (record.type === 'file' || record.type === 'image') {
    const filename = record.filename ?? record.file_name ?? record.name;
    if (typeof filename === 'string' && filename.trim()) return filename.trim();
    const source = record.source;
    if (source && typeof source === 'object') {
      const srcUrl = (source as Record<string, unknown>).url;
      if (typeof srcUrl === 'string' && srcUrl.trim()) {
        const local =
          localPathFromFileUrl(srcUrl) ??
          (srcUrl.startsWith('/') ? normalizePathString(srcUrl) : null);
        if (local) return fileNameFromPath(local);
      }
    }
    return null;
  }

  const direct =
    record.filename ?? record.name ?? record.file_name ?? record.fileName;
  if (typeof direct === 'string' && direct.trim()) return direct.trim();

  const pathValue =
    record.file_path ??
    record.filePath ??
    record.localPath ??
    record.local_path;
  if (typeof pathValue === 'string' && pathValue.trim()) {
    return fileNameFromPath(normalizePathString(pathValue));
  }

  const url = record.url;
  if (typeof url === 'string' && url.trim()) {
    const local = localPathFromFileUrl(url);
    if (local) return fileNameFromPath(local);
  }

  return null;
}

export function extractSendFileNamesFromPayload(payload: unknown): string[] {
  return extractSendFileArtifactsFromPayload(payload).map((item) => item.name);
}

export interface SendFileArtifactHint {
  name: string;
  artifactRef: string | null;
}

export function artifactRefFromSendFileBlock(obj: unknown): string | null {
  if (!obj || typeof obj !== 'object') return null;
  const record = obj as Record<string, unknown>;

  if (record.type === 'file' || record.type === 'image') {
    const source = record.source;
    if (source && typeof source === 'object') {
      const srcUrl = (source as Record<string, unknown>).url;
      if (typeof srcUrl === 'string' && srcUrl.trim()) {
        const src = srcUrl.trim();
        if (/^https?:\/\//i.test(src)) return `url:${src}`;
        const local =
          localPathFromFileUrl(src) ?? (src.startsWith('/') ? normalizePathString(src) : null);
        if (local) return `local:${local}`;
      }
    }
  }

  const url = record.url;
  if (typeof url === 'string' && url.trim()) {
    const trimmed = url.trim();
    if (/^https?:\/\//i.test(trimmed)) return `url:${trimmed}`;
    const local = localPathFromFileUrl(trimmed);
    if (local) return `local:${local}`;
  }

  const pathValue =
    record.localPath ??
    record.local_path ??
    record.file_path ??
    record.filePath;
  if (typeof pathValue === 'string' && pathValue.trim()) {
    return `local:${normalizePathString(pathValue)}`;
  }

  const objectKey = record.objectKey ?? record.object_key;
  if (typeof objectKey === 'string' && objectKey.trim()) {
    return `object:${objectKey.trim()}`;
  }

  return null;
}

export function extractSendFileArtifactsFromPayload(payload: unknown): SendFileArtifactHint[] {
  const hints: SendFileArtifactHint[] = [];
  const seen = new Set<string>();
  for (const candidate of iterSendFilePayloadCandidates(payload)) {
    const name = extractSendFileNameFromBlock(candidate);
    if (!name) continue;
    const artifactRef = artifactRefFromSendFileBlock(candidate);
    const dedupeKey = artifactRef ?? `name:${name}`;
    if (seen.has(dedupeKey)) continue;
    seen.add(dedupeKey);
    hints.push({ name, artifactRef });
  }
  return hints;
}

export function sendFileArtifactHintsFromToolParts(
  toolCall?: DeStreamPart | null,
  toolResult?: DeStreamPart | null
): SendFileArtifactHint[] {
  const hints: SendFileArtifactHint[] = [];
  const seen = new Set<string>();
  for (const payload of [toolCall?.toolInput, toolResult?.toolOutput]) {
    for (const hint of extractSendFileArtifactsFromPayload(payload)) {
      const dedupeKey = hint.artifactRef ?? `name:${hint.name}`;
      if (seen.has(dedupeKey)) continue;
      seen.add(dedupeKey);
      hints.push(hint);
    }
  }
  return hints;
}

export function collectSendFileNamesFromStreamParts(
  parts: DeStreamPart[] | undefined,
  toolName = 'send_file_to_user'
): string[] {
  if (!parts?.length) return [];
  const names = new Set<string>();
  for (const part of parts) {
    if (part.toolName !== toolName) continue;
    for (const payload of [part.toolInput, part.toolOutput]) {
      for (const name of extractSendFileNamesFromPayload(payload)) {
        names.add(name);
      }
    }
  }
  return [...names];
}
