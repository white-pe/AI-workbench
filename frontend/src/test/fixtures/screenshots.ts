import type { DeStreamPart } from '@/types/workbench';

export const SCREENSHOT_PATH =
  '/root/.copaw/workspaces/ShipWorker/browser/screenshots/run/03_candidates.png';

export const BAIDU_CAPTURE_PATH = '/root/.copaw/workspaces/default/browser/baidu_capture.png';

export const BAIDU_CAPTURE_COLLAPSED_PATH =
  '/root/.copaw/workspaces/default/browser/screenshots/baidu_capture.png';

export const BAIDU_STREAM_PATH =
  '/root/.copaw/workspaces/default/browser/browser/screenshots/baidu_capture.png';

export function buildBrowserUseScreenshotParts(
  path: string,
  options: { toolCallId?: string; sequence?: number } = {}
): DeStreamPart[] {
  const toolCallId = options.toolCallId ?? 'call-browser';
  const sequence = options.sequence ?? 1;
  const at = '12:00';
  const relativePath = path.includes('/browser/screenshots/')
    ? path.split('/browser/screenshots/').pop()!
    : path.split('/').pop()!;

  return [
    {
      id: 'call',
      type: 'tool_call',
      toolName: 'browser_use',
      toolCallId,
      toolInput: {
        action: 'screenshot',
        path: `screenshots/${relativePath}`
      },
      status: 'done',
      sequence,
      at
    },
    {
      id: 'result',
      type: 'tool_result',
      toolName: 'browser_use',
      toolCallId,
      toolOutput: [
        {
          type: 'text',
          text: JSON.stringify({ ok: true, message: `Screenshot saved to ${path}`, path })
        }
      ],
      status: 'done',
      sequence: sequence + 1,
      at
    }
  ];
}
