import type { DeMessage, DeMessageAgent, DeStreamPart } from '@/types/workbench';

const SCREENSHOT_PATH_PATTERN =
  /\/[^\s"'`<>]*\/browser\/screenshots\/[^\s"'`<>]+\.(?:gif|jpe?g|png|webp)/gi;

const WORKSPACE_SCREENSHOT_PATH_PATTERN =
  /\/[^\s"'`<>]*\/\.copaw\/workspaces\/[^\s"'`<>]+\.(?:gif|jpe?g|png|webp)/gi;

export interface BrowserExecutionScreenshot {
  id: string;
  path: string;
  filename: string;
  sequence: number;
  at: string;
  status?: DeStreamPart['status'];
  messageId?: string;
  author?: string;
}

interface ToolStreamGroup {
  id: string;
  sequence: number;
  at: string;
  status?: DeStreamPart['status'];
  call?: DeStreamPart;
  result?: DeStreamPart;
}

function isBrowserToolName(toolName?: string | null): boolean {
  if (!toolName) return false;
  const normalized = toolName.trim().toLowerCase();
  return normalized === 'browser_use' || normalized === 'browser' || normalized.includes('browser');
}

function unique(values: string[]): string[] {
  return [...new Set(values)];
}

function browserToolAction(toolInput: unknown): string | null {
  if (!toolInput || typeof toolInput !== 'object') return null;
  const action = (toolInput as Record<string, unknown>).action;
  return typeof action === 'string' ? action.trim().toLowerCase() : null;
}

function isBrowserScreenshotActionGroup(group: ToolStreamGroup): boolean {
  const toolName = group.call?.toolName ?? group.result?.toolName;
  if (!isBrowserToolName(toolName)) return false;
  const action = browserToolAction(group.call?.toolInput ?? group.result?.toolInput);
  return action === 'screenshot';
}

function pathsFromParsedJson(value: Record<string, unknown>): string[] {
  const paths: string[] = [];
  const pathValue = value.path;
  if (typeof pathValue === 'string' && pathValue.trim()) {
    paths.push(pathValue.trim());
  }
  const message = value.message;
  if (typeof message === 'string') {
    paths.push(...(message.match(SCREENSHOT_PATH_PATTERN) ?? []));
    paths.push(...(message.match(WORKSPACE_SCREENSHOT_PATH_PATTERN) ?? []));
  }
  return paths;
}

function screenshotPathsFromValue(value: unknown, depth = 0, browserTool = false): string[] {
  if (depth > 6 || value === null || value === undefined) return [];
  if (typeof value === 'string') {
    const matches = [...(value.match(SCREENSHOT_PATH_PATTERN) ?? [])];
    if (browserTool) {
      matches.push(...(value.match(WORKSPACE_SCREENSHOT_PATH_PATTERN) ?? []));
    }
    const trimmed = value.trim();
    if ((trimmed.startsWith('{') || trimmed.startsWith('[')) && trimmed.length < 100_000) {
      try {
        return unique([
          ...matches,
          ...screenshotPathsFromValue(JSON.parse(trimmed), depth + 1, browserTool)
        ]);
      } catch {
        return unique(matches);
      }
    }
    return unique(matches);
  }
  if (Array.isArray(value)) {
    return unique(value.flatMap((item) => screenshotPathsFromValue(item, depth + 1, browserTool)));
  }
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    const paths = browserTool ? pathsFromParsedJson(record) : [];
    return unique([
      ...paths,
      ...Object.values(record).flatMap((item) => screenshotPathsFromValue(item, depth + 1, browserTool))
    ]);
  }
  return [];
}

function screenshotPathsFromToolGroup(group: ToolStreamGroup): string[] {
  const browserTool = isBrowserToolName(group.call?.toolName ?? group.result?.toolName);
  const payloads = [
    group.result?.toolOutput,
    group.result?.content,
    group.call?.toolInput,
    group.call?.content
  ];
  const legacyPaths = screenshotPathsFromValue(payloads, 0, false);
  if (!browserTool) return unique(legacyPaths);
  if (!isBrowserScreenshotActionGroup(group)) return unique(legacyPaths);
  const browserPaths = screenshotPathsFromValue(payloads, 0, true);
  const resultPaths = screenshotPathsFromValue(
    [group.result?.toolOutput, group.result?.content],
    0,
    true
  );
  const callPaths = screenshotPathsFromValue([group.call?.toolInput, group.call?.content], 0, true);
  return unique([
    ...(resultPaths.length ? resultPaths : callPaths.length ? callPaths : browserPaths),
    ...legacyPaths
  ]);
}

function groupToolParts(parts: DeStreamPart[]): ToolStreamGroup[] {
  const groups = new Map<string, ToolStreamGroup>();
  for (const part of [...parts].sort((a, b) => a.sequence - b.sequence)) {
    if (part.type !== 'tool_call' && part.type !== 'tool_result') continue;
    const id = part.toolCallId || part.id;
    const existing = groups.get(id) ?? {
      id,
      sequence: part.sequence,
      at: part.at,
      status: part.status
    };
    existing.sequence = Math.min(existing.sequence, part.sequence);
    existing.at = part.at || existing.at;
    existing.status = part.status || existing.status;
    if (part.type === 'tool_call') existing.call = part;
    else existing.result = part;
    groups.set(id, existing);
  }
  return [...groups.values()].sort((a, b) => a.sequence - b.sequence);
}

function buildBrowserExecutionScreenshotsFromParts(
  parts: DeStreamPart[] = [],
  context?: { messageId?: string; author?: string }
): BrowserExecutionScreenshot[] {
  return groupToolParts(parts).flatMap((group) => {
    const paths = screenshotPathsFromToolGroup(group);
    return paths.map((path, index) => {
      const item: BrowserExecutionScreenshot = {
        id: `${group.id}-${index}`,
        path,
        filename: path.split('/').pop() || 'browser-screenshot',
        sequence: group.sequence,
        at: group.at,
        status: group.result?.status || group.call?.status
      };
      if (context?.messageId) item.messageId = context.messageId;
      if (context?.author) item.author = context.author;
      return item;
    });
  });
}

export function buildBrowserExecutionScreenshots(
  parts: DeStreamPart[] = []
): BrowserExecutionScreenshot[] {
  return buildBrowserExecutionScreenshotsFromParts(parts);
}

export function buildBrowserExecutionScreenshotsForToolParts(
  toolCall?: DeStreamPart,
  toolResult?: DeStreamPart
): BrowserExecutionScreenshot[] {
  const parts = [toolCall, toolResult].filter((part): part is DeStreamPart => !!part);
  return buildBrowserExecutionScreenshotsFromParts(parts);
}

function isAgentMessage(message: DeMessage): message is DeMessageAgent {
  return message.kind === 'agent';
}

export function buildBrowserExecutionScreenshotsFromMessages(
  messages: DeMessage[] = []
): BrowserExecutionScreenshot[] {
  return messages
    .filter(isAgentMessage)
    .flatMap((message, messageIndex) =>
      buildBrowserExecutionScreenshotsFromParts(message.streamParts, {
        messageId: message.id,
        author: message.author
      }).map((screenshot) => ({
        ...screenshot,
        id: `${message.id}-${screenshot.id}`,
        sequence: messageIndex * 10_000 + screenshot.sequence
      }))
    )
    .sort((a, b) => a.sequence - b.sequence);
}
