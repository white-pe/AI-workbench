import { describe, expect, it } from 'vitest';
import type { DeMessage, DeStreamPart } from '@/types/workbench';
import {
  buildBrowserExecutionScreenshots,
  buildBrowserExecutionScreenshotsFromMessages
} from '@/utils/browserScreenshots';

describe('buildBrowserExecutionScreenshots', () => {
  it('extracts and deduplicates screenshot paths from nested browser_use output text', () => {
    const path =
      '/root/.copaw/workspaces/ShipWorker/browser/screenshots/check_interview_candidates_20260602_120000/03_interview_candidates_list.png';
    const parts: DeStreamPart[] = [
      {
        id: 'call',
        type: 'tool_call',
        toolName: 'browser_use',
        toolCallId: 'call-browser',
        toolInput: {
          action: 'screenshot',
          path: 'screenshots/check_interview_candidates_20260602_120000/03_interview_candidates_list.png'
        },
        status: 'done',
        sequence: 1,
        at: '12:00'
      },
      {
        id: 'result',
        type: 'tool_result',
        toolName: 'browser_use',
        toolCallId: 'call-browser',
        toolOutput: [
          {
            type: 'text',
            text: JSON.stringify({ ok: true, message: `Screenshot saved to ${path}`, path })
          }
        ],
        status: 'done',
        sequence: 2,
        at: '12:00'
      }
    ];

    expect(buildBrowserExecutionScreenshots(parts)).toEqual([
      {
        id: 'call-browser-0',
        path,
        filename: '03_interview_candidates_list.png',
        sequence: 1,
        at: '12:00',
        status: 'done'
      }
    ]);
  });

  it('prefers the saved absolute path from tool output over the relative screenshot input', () => {
    const path =
      '/root/.copaw/workspaces/ShipWorker/browser/browser/screenshots/crew_queries_20260604_145449/10_psychological_dashboard.png';
    const parts: DeStreamPart[] = [
      {
        id: 'call',
        type: 'tool_call',
        toolName: 'browser_use',
        toolCallId: 'call-browser',
        toolInput: {
          action: 'screenshot',
          path: 'browser/screenshots/crew_queries_20260604_145449/10_psychological_dashboard.png'
        },
        status: 'done',
        sequence: 1,
        at: '14:54'
      },
      {
        id: 'result',
        type: 'tool_result',
        toolName: 'browser_use',
        toolCallId: 'call-browser',
        toolOutput: [
          {
            type: 'text',
            text: JSON.stringify({ ok: true, message: `Screenshot saved to ${path}`, path })
          }
        ],
        status: 'done',
        sequence: 2,
        at: '14:54'
      }
    ];

    expect(buildBrowserExecutionScreenshots(parts)).toMatchObject([
      {
        path,
        filename: '10_psychological_dashboard.png'
      }
    ]);
  });

  it('extracts workspace-root screenshot paths from browser_use tool output', () => {
    const path = '/root/.copaw/workspaces/default/example_website_screenshot.png';
    const parts: DeStreamPart[] = [
      {
        id: 'call',
        type: 'tool_call',
        toolName: 'browser_use',
        toolCallId: 'call-browser',
        toolInput: {
          action: 'screenshot',
          path: '/root/.copaw/workspaces/default/example_website_screenshot.png',
          full_page: false
        },
        status: 'done',
        sequence: 1,
        at: '12:00'
      },
      {
        id: 'result',
        type: 'tool_result',
        toolName: 'browser_use',
        toolCallId: 'call-browser',
        toolOutput: [
          {
            type: 'text',
            text: JSON.stringify({
              ok: true,
              message: `screenshot saved to ${path}`,
              path
            })
          }
        ],
        status: 'done',
        sequence: 2,
        at: '12:00'
      }
    ];

    expect(buildBrowserExecutionScreenshots(parts)).toEqual([
      {
        id: 'call-browser-0',
        path,
        filename: 'example_website_screenshot.png',
        sequence: 1,
        at: '12:00',
        status: 'done'
      }
    ]);
  });

  it('ignores non-browser image paths', () => {
    const parts: DeStreamPart[] = [
      {
        id: 'result',
        type: 'tool_result',
        toolOutput: { path: '/root/.copaw/workspaces/ShipWorker/media/report.png' },
        sequence: 1,
        at: '12:00'
      }
    ];

    expect(buildBrowserExecutionScreenshots(parts)).toEqual([]);
  });

  it('ignores cookie path fields from browser_use cookies_set tool calls', () => {
    const fieldsJson = JSON.stringify([
      {
        name: 'Admin-Token',
        value: 'token-value',
        domain: 'sailing.linli-tech.cn',
        path: '/'
      },
      {
        name: 'username',
        value: 'linlikeji',
        domain: 'sailing.linli-tech.cn',
        path: '/'
      }
    ]);
    const parts: DeStreamPart[] = [
      {
        id: 'call',
        type: 'tool_call',
        toolName: 'browser_use',
        toolCallId: 'call-cookies',
        toolInput: {
          action: 'cookies_set',
          fields_json: fieldsJson
        },
        status: 'done',
        sequence: 1,
        at: '12:00'
      },
      {
        id: 'result',
        type: 'tool_result',
        toolName: 'browser_use',
        toolCallId: 'call-cookies',
        toolOutput: [
          {
            type: 'text',
            text: JSON.stringify({ ok: true, message: 'Injected 2 cookie(s)' })
          }
        ],
        status: 'done',
        sequence: 2,
        at: '12:00'
      }
    ];

    expect(buildBrowserExecutionScreenshots(parts)).toEqual([]);
  });

  it('aggregates screenshots from agent messages and keeps message context', () => {
    const path =
      '/root/.copaw/workspaces/ShipWorker/browser/screenshots/check_interview_candidates/04_detail.png';
    const messages: DeMessage[] = [
      {
        id: 'user-1',
        kind: 'user_text',
        at: '11:59',
        author: '用户',
        text: '开始',
        mentions: []
      },
      {
        id: 'agent-1',
        kind: 'agent',
        at: '12:00',
        author: 'ShipWorker',
        authorRole: 'Agent',
        summary: '执行中',
        statusLabel: '执行中',
        status: 'running',
        streamParts: [
          {
            id: 'result',
            type: 'tool_result',
            toolCallId: 'call-browser',
            toolOutput: { path },
            status: 'done',
            sequence: 8,
            at: '12:00'
          }
        ]
      }
    ];

    expect(buildBrowserExecutionScreenshotsFromMessages(messages)).toMatchObject([
      {
        id: 'agent-1-call-browser-0',
        path,
        filename: '04_detail.png',
        at: '12:00',
        status: 'done',
        messageId: 'agent-1',
        author: 'ShipWorker'
      }
    ]);
  });
});
