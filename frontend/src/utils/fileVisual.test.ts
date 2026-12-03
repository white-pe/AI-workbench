import { describe, expect, it } from 'vitest';
import type { DeFileItem } from '@/types/workbench';
import { isImageFile, isTextPreviewable, resolveFileVisual } from '@/utils/fileVisual';

function file(partial: Partial<DeFileItem> & Pick<DeFileItem, 'id' | 'name' | 'ext'>): DeFileItem {
  return {
    who: 'Agent',
    when: '刚刚',
    size: '1 KB',
    ...partial
  };
}

describe('isImageFile', () => {
  it('detects image mime types', () => {
    expect(isImageFile(file({ id: '1', name: 'a.bin', ext: 'doc', mimeType: 'image/png' }))).toBe(
      true
    );
  });

  it('detects image suffixes', () => {
    expect(isImageFile(file({ id: '2', name: 'photo.png', ext: 'doc' }))).toBe(true);
  });
});

describe('isTextPreviewable', () => {
  it('allows txt ext and text/* mime', () => {
    expect(isTextPreviewable(file({ id: '9', name: 'notes.txt', ext: 'txt' }))).toBe(true);
    expect(
      isTextPreviewable(
        file({ id: '10', name: 'outline.md', ext: 'doc', mimeType: 'text/markdown' })
      )
    ).toBe(true);
  });

  it('allows markdown suffix without mime', () => {
    expect(isTextPreviewable(file({ id: '11', name: 'readme.md', ext: 'doc' }))).toBe(true);
  });
});

describe('resolveFileVisual', () => {
  it('prefers mime over ext for images', () => {
    const visual = resolveFileVisual(
      file({ id: '3', name: 'after_upload_test.png', ext: 'doc', mimeType: 'image/png' })
    );
    expect(visual.kind).toBe('image');
    expect(visual.showThumbnail).toBe(true);
  });

  it('maps pdf by suffix', () => {
    const visual = resolveFileVisual(file({ id: '4', name: 'report.pdf', ext: 'pdf' }));
    expect(visual.kind).toBe('pdf');
    expect(visual.tone).toBe('danger');
  });

  it('maps markdown to text', () => {
    const visual = resolveFileVisual(
      file({ id: '5', name: 'outline.md', ext: 'doc', mimeType: 'text/markdown' })
    );
    expect(visual.kind).toBe('text');
  });

  it('maps json to code', () => {
    const visual = resolveFileVisual(file({ id: '6', name: 'config.json', ext: 'txt' }));
    expect(visual.kind).toBe('code');
    expect(visual.label).toBe('CODE');
  });

  it('falls back to ext bucket', () => {
    const visual = resolveFileVisual(file({ id: '7', name: 'slides.pptx', ext: 'ppt' }));
    expect(visual.kind).toBe('ppt');
  });

  it('maps zip archives', () => {
    const visual = resolveFileVisual(file({ id: '8', name: 'bundle.zip', ext: 'doc' }));
    expect(visual.kind).toBe('archive');
  });
});
