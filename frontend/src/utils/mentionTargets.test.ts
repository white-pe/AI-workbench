import { describe, expect, it } from 'vitest';
import type { DeMember, DeMessageMention } from '@/types/workbench';
import { buildMentionTextSegments } from '@/utils/mentionTargets';

const linShifu: DeMessageMention = {
  targetKind: 'user',
  targetId: 'u-102',
  displayName: '林师傅'
};

const zhangLaoban: DeMessageMention = {
  targetKind: 'user',
  targetId: 'u-99',
  displayName: '张老板'
};

const humanMembers: DeMember[] = [
  { id: 'u-1', name: '林', role: '用户', tag: '用户' },
  { id: 'u-102', name: '林师傅', role: '用户', tag: '用户' }
];

describe('buildMentionTextSegments', () => {
  it('highlights @林师傅 before Chinese comma', () => {
    const segments = buildMentionTextSegments('@林师傅，大家好', [linShifu]);
    expect(segments).toEqual([
      { kind: 'mention', text: '@林师傅' },
      { kind: 'text', text: '，大家好' }
    ]);
  });

  it('does not prepend mentions missing from body', () => {
    const segments = buildMentionTextSegments('请审核。', [zhangLaoban]);
    expect(segments).toEqual([{ kind: 'text', text: '请审核。' }]);
  });

  it('falls back to human members when mentions empty', () => {
    const segments = buildMentionTextSegments('@林师傅，你好', undefined, humanMembers);
    expect(segments[0]).toEqual({ kind: 'mention', text: '@林师傅' });
  });

  it('prefers longer name when 林 and 林师傅 both exist', () => {
    const segments = buildMentionTextSegments('@林师傅，', undefined, humanMembers);
    expect(segments).toEqual([
      { kind: 'mention', text: '@林师傅' },
      { kind: 'text', text: '，' }
    ]);
  });

  it('does not treat @提醒 as 张老板', () => {
    const segments = buildMentionTextSegments('完成@提醒', [zhangLaoban]);
    expect(segments.every((s) => s.kind === 'text')).toBe(true);
  });
});
