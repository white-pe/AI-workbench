import { describe, expect, it } from 'vitest';
import type { DeFileItem } from '@/types/workbench';
import {
  fileAccessUrlById,
  fileAccessUrlByPath,
  isBrowserScreenshotFile,
  isHumanVisibleFile,
  normalizeFileAccessUrl,
  resolveApiPathPrefix,
  resolveFileAccessUrl
} from '@/utils/fileAccess';

describe('fileAccess', () => {
  it('builds access URLs with event id', () => {
    expect(fileAccessUrlById('evt-1', 'f-1')).toContain('/events/evt-1/files/f-1/access');
    expect(fileAccessUrlByPath('evt-1', '/tmp/a.png')).toContain('path=');
  });

  it('rewrites local backend accessUrl to same-origin api path', () => {
    const file: DeFileItem = {
      id: 'f-1',
      name: 'a.pdf',
      who: '用户',
      when: 'now',
      size: '1 KB',
      ext: 'pdf',
      accessUrl: 'http://127.0.0.1:9001/api/v1/events/evt-1/files/f-1/access'
    };
    expect(resolveFileAccessUrl('evt-1', file)).toBe('/api/v1/events/evt-1/files/f-1/access');
  });

  it('keeps external accessUrl unchanged', () => {
    expect(normalizeFileAccessUrl('https://bucket.oss.aliyuncs.com/object')).toBe(
      'https://bucket.oss.aliyuncs.com/object'
    );
    const file: DeFileItem = {
      id: 'f-1',
      name: 'a.pdf',
      who: '用户',
      when: 'now',
      size: '1 KB',
      ext: 'pdf',
      accessUrl: 'https://example.com/access'
    };
    expect(resolveFileAccessUrl('evt-1', file)).toBe('https://example.com/access');
  });

  it('rewrites legacy /api/v1 backend URLs to configured API prefix', () => {
    const file: DeFileItem = {
      id: 'f-2',
      name: 'b.pdf',
      who: '用户',
      when: 'now',
      size: '1 KB',
      ext: 'pdf',
      accessUrl: 'http://127.0.0.1:9001/api/v1/events/evt-2/files/f-2/access'
    };
    const prefix = resolveApiPathPrefix('/workbench/api/v1');
    expect(prefix).toBe('/workbench/api/v1');
    expect(normalizeFileAccessUrl(file.accessUrl!, '/workbench/api/v1')).toBe(
      '/workbench/api/v1/events/evt-2/files/f-2/access'
    );
  });

  it('filters browser screenshots from human-visible files', () => {
    const screenshot: DeFileItem = {
      id: 'f-shot',
      name: 'shot.png',
      who: 'Agent',
      when: 'now',
      size: '1 KB',
      ext: 'txt',
      description: 'browser_screenshot'
    };
    expect(isBrowserScreenshotFile(screenshot)).toBe(true);
    expect(isHumanVisibleFile(screenshot)).toBe(false);
  });
});
