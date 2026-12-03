import { describe, expect, it } from 'vitest';
import type { DeFileItem, DeMessageUserText } from '@/types/workbench';
import { fileItemsForUserMessage, isImageFile } from '@/utils/messageFileAttachments';

describe('messageFileAttachments', () => {
  const files: DeFileItem[] = [
    {
      id: 'f-1',
      name: 'note.txt',
      who: '用户',
      when: '10:00',
      size: '1 KB',
      ext: 'txt'
    },
    {
      id: 'f-2',
      name: 'photo.png',
      who: '用户',
      when: '10:01',
      size: '2 MB',
      ext: 'doc',
      mimeType: 'image/png'
    }
  ];

  it('isImageFile detects mime and suffix', () => {
    expect(isImageFile(files[1])).toBe(true);
    expect(isImageFile(files[0])).toBe(false);
    expect(isImageFile({ ...files[0], name: 'pic.webp' })).toBe(true);
  });

  it('fileItemsForUserMessage preserves fileIds order', () => {
    const message: DeMessageUserText = {
      id: 'm1',
      kind: 'user_text',
      at: '10:00',
      author: '用户',
      text: '请看附件',
      fileIds: ['f-2', 'f-1', 'missing']
    };
    expect(fileItemsForUserMessage(message, files).map((f) => f.id)).toEqual(['f-2', 'f-1']);
  });

  it('fileItemsForUserMessage returns empty without fileIds', () => {
    const message: DeMessageUserText = {
      id: 'm1',
      kind: 'user_text',
      at: '10:00',
      author: '用户',
      text: '纯文本'
    };
    expect(fileItemsForUserMessage(message, files)).toEqual([]);
  });
});
