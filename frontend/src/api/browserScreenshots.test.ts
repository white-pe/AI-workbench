import { describe, expect, it } from 'vitest';
import {
  canLoadScreenshotPath,
  resolveBrowserScreenshotUrl,
  screenshotAccessReadyForOss
} from '@/api/browserScreenshots';
import {
  BAIDU_CAPTURE_PATH,
  BAIDU_STREAM_PATH,
  SCREENSHOT_PATH
} from '@/test/fixtures/screenshots';

describe('browser screenshot access', () => {
  it('returns null when path is not ingested yet', () => {
    expect(resolveBrowserScreenshotUrl(SCREENSHOT_PATH, {})).toBeNull();
    expect(canLoadScreenshotPath(SCREENSHOT_PATH, {})).toBe(false);
  });

  it('returns null when access map lacks fileId', () => {
    const accessMap = {
      [SCREENSHOT_PATH]: {
        accessUrl: '/api/v1/events/evt-1/files/access?path=x'
      }
    };
    expect(resolveBrowserScreenshotUrl(SCREENSHOT_PATH, accessMap)).toBeNull();
    expect(canLoadScreenshotPath(SCREENSHOT_PATH, accessMap)).toBe(false);
  });

  it('resolves screenshot access by filename when stream path differs slightly', () => {
    const accessMap = {
      [BAIDU_CAPTURE_PATH]: {
        fileId: 'f-shot',
        accessUrl: 'http://127.0.0.1:9001/api/v1/events/evt-1/files/f-shot/access'
      }
    };
    expect(canLoadScreenshotPath(BAIDU_STREAM_PATH, accessMap)).toBe(true);
    expect(resolveBrowserScreenshotUrl(BAIDU_STREAM_PATH, accessMap)).toBe(
      '/api/v1/events/evt-1/files/f-shot/access'
    );
  });

  it('resolves ingested screenshot by fileId access url', () => {
    const accessMap = {
      [SCREENSHOT_PATH]: {
        fileId: 'f-shot',
        accessUrl: 'http://127.0.0.1:9001/api/v1/events/evt-1/files/f-shot/access',
        ossSyncState: 'pending' as const
      }
    };
    expect(canLoadScreenshotPath(SCREENSHOT_PATH, accessMap)).toBe(true);
    expect(resolveBrowserScreenshotUrl(SCREENSHOT_PATH, accessMap)).toBe(
      '/api/v1/events/evt-1/files/f-shot/access'
    );
    expect(screenshotAccessReadyForOss(accessMap[SCREENSHOT_PATH])).toBe(false);
  });

  it('detects OSS-ready screenshot access', () => {
    const access = {
      fileId: 'f-shot',
      accessUrl: '/api/v1/events/evt-1/files/f-shot/access',
      ossSyncState: 'ready' as const,
      signedDownloadUrl: 'https://bucket.oss.aliyuncs.com/shot.png?sig=1'
    };
    expect(screenshotAccessReadyForOss(access)).toBe(true);
  });
});
