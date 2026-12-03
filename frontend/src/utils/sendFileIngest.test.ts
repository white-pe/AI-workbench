import { describe, expect, it } from 'vitest';
import type { DeFileItem, DeMessageAgent, DeSendFileIngestState } from '@/types/workbench';
import { COPAW_DECLARATION_PATH } from '@/test/fixtures/copawSendFile';
import { deliverableFile, fileItem, screenshotFile } from '@/test/fixtures/files';
import {
  BAIDU_CAPTURE_COLLAPSED_PATH,
  BAIDU_CAPTURE_PATH,
  BAIDU_STREAM_PATH,
  SCREENSHOT_PATH
} from '@/test/fixtures/screenshots';
import {
  buildSendFileToolItem,
  ingestPayloadForFile,
  workerIngestMessage
} from '@/test/fixtures/sendFileIngest';
import {
  pendingSendFilesForToolTimelineItem,
  sendFileItemsForToolTimelineItem
} from '@/utils/workbenchDisplay';
import {
  applyFileIngestedToDetail,
  browserScreenshotPathCandidates,
  buildScreenshotAccessFromIngest,
  hydrateScreenshotAccessMap,
  isBrowserScreenshotArtifactRef,
  lookupScreenshotAccessForHint,
  mergeDeliveredScreenshotFilesFromMessages,
  mergeIngestedFile,
  resolveSendFileIngestKey,
  shouldMergeIngestedFileIntoDetail,
  upsertScreenshotAccessMap
} from '@/utils/sendFileIngest';

describe('sendFile ingest display helpers', () => {
  const message = workerIngestMessage();
  const toolItem = () => buildSendFileToolItem();

  it('shows loading placeholder when tool_result is done but file not yet ingested', () => {
    const pending = pendingSendFilesForToolTimelineItem(
      message,
      [],
      {},
      'evt-1',
      toolItem()
    );
    expect(pending).toEqual([
      expect.objectContaining({
        name: 'declaration.docx',
        status: 'loading'
      })
    ]);
    expect(sendFileItemsForToolTimelineItem(message, [], toolItem())).toEqual([]);
  });

  it('hides placeholder after file appears in event files', () => {
    const files: DeFileItem[] = [
      deliverableFile({
        id: 'f-1',
        name: 'declaration.docx',
        artifactRef: `local:${COPAW_DECLARATION_PATH}`
      })
    ];
    const item = toolItem();
    expect(sendFileItemsForToolTimelineItem(message, files, item)).toHaveLength(1);
    expect(pendingSendFilesForToolTimelineItem(message, files, {}, 'evt-1', item)).toEqual([]);
  });

  it('shows deliverable card when ingest is done but file is browser_screenshot', () => {
    const artifactRef = `local:${BAIDU_CAPTURE_PATH}`;
    const key = resolveSendFileIngestKey('evt-1', message.id, artifactRef, 'baidu_screenshot.png');
    const screenshot = screenshotFile(BAIDU_CAPTURE_PATH, {
      accessUrl: '/api/v1/events/evt-1/files/access?artifactRef=local%3A%2Froot'
    });
    const ingestStates: Record<string, DeSendFileIngestState> = {
      [key]: {
        status: 'done',
        eventId: 'evt-1',
        messageId: message.id,
        artifactRef,
        name: 'baidu_screenshot.png',
        file: screenshot
      }
    };
    const item = buildSendFileToolItem({
      toolCallId: 'call_shot',
      filePath: BAIDU_CAPTURE_PATH,
      filename: 'baidu_screenshot.png'
    });
    expect(sendFileItemsForToolTimelineItem(message, [], item, ingestStates, 'evt-1')).toEqual([
      screenshot
    ]);
    expect(pendingSendFilesForToolTimelineItem(message, [], ingestStates, 'evt-1', item)).toEqual(
      []
    );
  });

  it('shows failed state from ingest map', () => {
    const artifactRef = `local:${COPAW_DECLARATION_PATH}`;
    const key = resolveSendFileIngestKey('evt-1', message.id, artifactRef, 'declaration.docx');
    const ingestStates: Record<string, DeSendFileIngestState> = {
      [key]: {
        status: 'failed',
        eventId: 'evt-1',
        messageId: message.id,
        artifactRef,
        name: 'declaration.docx',
        errorCode: 'fetch_failed'
      }
    };
    const pending = pendingSendFilesForToolTimelineItem(
      message,
      [],
      ingestStates,
      'evt-1',
      toolItem()
    );
    expect(pending[0]?.status).toBe('failed');
  });

  it('mergeIngestedFile dedupes by artifactRef', () => {
    const existing = deliverableFile({
      id: 'f-old',
      name: 'declaration.docx',
      artifactRef: `local:${COPAW_DECLARATION_PATH}`
    });
    const incoming = { ...existing, id: 'f-new', size: '2 KB' };
    const merged = mergeIngestedFile([existing], incoming);
    expect(merged).toHaveLength(1);
    expect(merged[0]?.id).toBe('f-new');
  });

  it('applyFileIngestedToDetail keeps screenshots out of detail.files', () => {
    const deliverable = fileItem({
      id: 'f-1',
      name: 'report.pdf',
      ext: 'pdf',
      artifactRef: 'local:/root/.copaw/workspaces/a/report.pdf'
    });
    const screenshot = screenshotFile(SCREENSHOT_PATH, {
      accessUrl: 'http://127.0.0.1:9001/api/v1/events/evt-1/files/f-shot/access'
    });
    const payload = ingestPayloadForFile({
      ...screenshot,
      accessUrl: screenshot.accessUrl
    });

    const result = applyFileIngestedToDetail([deliverable], payload);
    expect(result?.mergedIntoDetail).toBe(false);
    expect(result?.files).toEqual([deliverable]);
    expect(result?.screenshotAccess).toEqual({
      path: SCREENSHOT_PATH,
      accessUrl: screenshot.accessUrl,
      fileId: 'f-shot',
      ossSyncState: 'pending',
      signedDownloadUrl: null
    });
    expect(shouldMergeIngestedFileIntoDetail(screenshot)).toBe(false);
  });

  it.each([
    {
      label: 'workspace image via send_file',
      path: BAIDU_CAPTURE_PATH,
      mergedIntoDetail: true,
      initialFiles: [] as DeFileItem[]
    },
    {
      label: 'send_file deliverable',
      path: COPAW_DECLARATION_PATH,
      mergedIntoDetail: true,
      initialFiles: [] as DeFileItem[],
      name: 'declaration.docx'
    }
  ])('$label', ({ path, mergedIntoDetail, initialFiles, name }) => {
    const fileName = name ?? path.split('/').pop()!;
    const incoming = deliverableFile({
      id: mergedIntoDetail && name ? 'f-2' : 'f-shot',
      name: fileName,
      size: name ? '2 KB' : '93 KB',
      artifactRef: `local:${path}`,
      accessUrl: 'http://127.0.0.1:9001/api/v1/events/evt-1/files/f-shot/access'
    });
    const result = applyFileIngestedToDetail(initialFiles, ingestPayloadForFile(incoming));
    expect(result?.mergedIntoDetail).toBe(mergedIntoDetail);
    if (mergedIntoDetail) {
      expect(result?.files).toEqual([incoming]);
    }
    if (path.includes('baidu_screenshot')) {
      expect(result?.screenshotAccess?.path).toBe(path);
    }
    if (name === 'declaration.docx') {
      expect(result?.screenshotAccess).toBeNull();
    }
  });

  it.each([
    {
      path: SCREENSHOT_PATH,
      collapsed: SCREENSHOT_PATH
    },
    {
      path: BAIDU_STREAM_PATH,
      collapsed: BAIDU_CAPTURE_COLLAPSED_PATH
    }
  ])('upsertScreenshotAccessMap registers path $path', ({ path, collapsed }) => {
    const next = upsertScreenshotAccessMap({}, {
      path: collapsed,
      accessUrl: 'http://127.0.0.1:9001/api/v1/events/evt-1/files/f-shot/access',
      fileId: 'f-shot'
    });
    expect(next[collapsed]?.fileId).toBe('f-shot');
    if (path !== collapsed) {
      expect(next[path]?.fileId).toBe('f-shot');
      expect(browserScreenshotPathCandidates(collapsed)).toContain(path);
    }
    expect(isBrowserScreenshotArtifactRef(`local:${collapsed}`)).toBe(true);
  });

  it('buildScreenshotAccessFromIngest requires ingested file id', () => {
    expect(
      buildScreenshotAccessFromIngest({
        eventId: 'evt-1',
        messageId: 'msg-1',
        artifactRef: `local:${SCREENSHOT_PATH}`,
        name: '03_candidates.png',
        accessUrl: '/api/v1/events/evt-1/files/access?artifactRef=local%3A%2Froot'
      })
    ).toBeNull();
  });

  it('mergeDeliveredScreenshotFilesFromMessages adds send_file-delivered screenshots', () => {
    const messages = [
      {
        id: 'msg-worker',
        kind: 'agent',
        at: '10:00',
        author: 'Agent',
        summary: '',
        status: 'done',
        statusLabel: '已完成',
        streamParts: [
          {
            id: 'p-call',
            type: 'tool_call',
            toolName: 'send_file_to_user',
            toolCallId: 'call_1',
            toolInput: { file_path: BAIDU_CAPTURE_PATH },
            sequence: 1,
            at: '10:00'
          },
          {
            id: 'p-result',
            type: 'tool_result',
            toolName: 'send_file_to_user',
            toolCallId: 'call_1',
            toolOutput: [
              {
                type: 'file',
                source: { type: 'url', url: `file://${BAIDU_CAPTURE_PATH}` },
                filename: 'baidu_capture.png'
              }
            ],
            status: 'done',
            sequence: 2,
            at: '10:01'
          }
        ]
      }
    ] as import('@/types/workbench').DeMessage[];
    const screenshotAccess = [
      {
        path: BAIDU_CAPTURE_PATH,
        fileId: 'f-shot',
        accessUrl: '/api/v1/events/evt-1/files/f-shot/access'
      }
    ];
    const merged = mergeDeliveredScreenshotFilesFromMessages([], messages, screenshotAccess);
    expect(merged).toHaveLength(1);
    expect(merged[0]?.name).toBe('baidu_capture.png');
    expect(merged[0]?.id).toBe('f-shot');
    expect(merged[0]?.description).toBeUndefined();

    const agent = messages[0] as DeMessageAgent;
    const timelineItem = {
      id: 'tool-1',
      kind: 'tool' as const,
      sequence: 2,
      toolCall: agent.streamParts![0],
      toolResult: agent.streamParts![1]
    };
    expect(sendFileItemsForToolTimelineItem(agent, merged, timelineItem, {}, 'evt-1')).toHaveLength(
      1
    );
    expect(
      pendingSendFilesForToolTimelineItem(agent, merged, {}, 'evt-1', timelineItem)
    ).toEqual([]);
  });

  it('lookupScreenshotAccessForHint matches workspace browser image paths', () => {
    const accessByPath = {
      [BAIDU_CAPTURE_PATH]: { fileId: 'f-shot', accessUrl: '/api/v1/events/evt-1/files/f-shot/access' }
    };
    expect(
      lookupScreenshotAccessForHint(
        { name: 'baidu_capture.png', artifactRef: `local:${BAIDU_CAPTURE_PATH}` },
        accessByPath
      )?.fileId
    ).toBe('f-shot');
  });

  it('hydrateScreenshotAccessMap merges cold-start entries', () => {
    const next = hydrateScreenshotAccessMap({}, [
      {
        path: SCREENSHOT_PATH,
        fileId: 'f-shot',
        accessUrl: '/api/v1/events/evt-1/files/f-shot/access'
      }
    ]);
    expect(next[SCREENSHOT_PATH]?.fileId).toBe('f-shot');
  });
});
