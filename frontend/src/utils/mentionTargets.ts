import type { DeMember, DeMessageMention } from '@/types/workbench';
import { isHumanMember } from '@/utils/messageMentions';
import { isCompleteMentionAt } from '@/utils/mentionTextBoundary';

export function isDigitalMention(mention: DeMessageMention): boolean {
  return mention.targetKind === 'manager' || mention.targetKind === 'agent';
}

export type MemberIdentityKind = 'collaborator' | 'manager' | 'worker';

export function memberIdentityKind(member: DeMember): MemberIdentityKind {
  if (isHumanMember(member)) return 'collaborator';
  const tag = (member.tag || '').toLowerCase();
  const role = (member.role || '').toLowerCase();
  if (tag === 'manager' || role.includes('manager') || member.role === 'Manager') {
    return 'manager';
  }
  return 'worker';
}

export function memberIdentityLabel(member: DeMember): string {
  const kind = memberIdentityKind(member);
  if (kind === 'collaborator') return '协作者';
  if (kind === 'manager') return 'Manager';
  return 'Worker';
}

export function mentionBlockReasonLabel(reason: DeMember['mentionBlockReason']): string {
  if (reason === 'executing') return '执行中';
  if (reason === 'not_started') return '尚未执行';
  if (reason === 'self') return '自己';
  return '';
}

/** Resolve human @ label from targetId when protocol omits displayName. */
export function resolveUserMentionLabel(
  mention: { targetKind?: string; targetId?: string; displayName?: string },
  members: DeMember[] = []
): string | null {
  if (mention.targetKind !== 'user' || !mention.targetId) return null;
  const explicit = mention.displayName?.trim();
  if (explicit) return explicit;
  const member = members.find((m) => m.id === mention.targetId);
  if (member?.name) return member.name;
  const uid = mention.targetId.replace(/^u-/, '');
  return uid ? `用户${uid}` : mention.targetId;
}

export function sortMentionPickerMembers(members: DeMember[]): DeMember[] {
  const humans: DeMember[] = [];
  const managers: DeMember[] = [];
  const workers: DeMember[] = [];

  for (const member of members) {
    if (member.mentionBlockReason === 'self') continue;
    if (isHumanMember(member)) {
      humans.push(member);
    } else if ((member.tag || '').toLowerCase() === 'manager' || (member.role || '').toLowerCase().includes('manager')) {
      managers.push(member);
    } else {
      workers.push(member);
    }
  }

  return [...humans, ...managers, ...workers];
}

export function validateMentionsLocally(
  mentions: DeMessageMention[],
  members: DeMember[]
): string | null {
  if (!mentions.length) return null;

  const digital = mentions.filter(isDigitalMention);
  if (digital.length > 1) {
    const names = digital.map((m) => m.displayName).join('、');
    return `一条消息最多 @ 一位 Manager 或业务 Agent（当前：${names}）`;
  }

  const byId = new Map(members.map((m) => [m.id, m]));
  for (const mention of mentions) {
    const member = byId.get(mention.targetId);
    if (!member) {
      return `无法 @ 未知成员：${mention.displayName}`;
    }
    if (member.mentionable !== false) continue;
    const reason = mentionBlockReasonLabel(member.mentionBlockReason);
    if (reason) {
      return `「${member.name}」${reason}，暂不可 @`;
    }
    return `「${member.name}」暂不可 @`;
  }

  return null;
}

export type MentionTextSegment =
  | { kind: 'text'; text: string }
  | { kind: 'mention'; text: string };

type MentionHighlightCandidate = Pick<DeMessageMention, 'displayName' | 'targetId'>;

function humanMembersToSyntheticMentions(members: DeMember[]): MentionHighlightCandidate[] {
  return members
    .filter(isHumanMember)
    .filter((member) => member.name.trim())
    .map((member) => ({
      targetId: member.id,
      displayName: member.name.trim()
    }));
}

function mentionHighlightCandidates(
  mentions: DeMessageMention[] | undefined,
  members: DeMember[] | undefined
): MentionHighlightCandidate[] {
  if (mentions?.length) {
    const byId = new Map<string, MentionHighlightCandidate>();
    for (const mention of mentions) {
      const name =
        mention.displayName?.trim() ||
        resolveUserMentionLabel(mention, members ?? []) ||
        '';
      if (!name) continue;
      if (!byId.has(mention.targetId)) {
        byId.set(mention.targetId, { targetId: mention.targetId, displayName: name });
      }
    }
    return [...byId.values()];
  }
  return humanMembersToSyntheticMentions(members ?? []);
}

function scanMentionSegments(body: string, candidates: MentionHighlightCandidate[]): MentionTextSegment[] {
  if (!body) return [];
  const sortedByName = [...candidates].sort((a, b) => b.displayName.length - a.displayName.length);
  const segments: MentionTextSegment[] = [];
  let cursor = 0;

  while (cursor < body.length) {
    const at = body.indexOf('@', cursor);
    if (at < 0) {
      segments.push({ kind: 'text', text: body.slice(cursor) });
      break;
    }
    if (at > cursor) {
      segments.push({ kind: 'text', text: body.slice(cursor, at) });
    }
    let matchedName: string | null = null;
    const remainder = body.slice(at + 1);
    for (const candidate of sortedByName) {
      if (isCompleteMentionAt(remainder, candidate.displayName)) {
        matchedName = candidate.displayName;
        break;
      }
    }
    if (matchedName) {
      const token = `@${matchedName}`;
      segments.push({ kind: 'mention', text: token });
      cursor = at + token.length;
      continue;
    }
    const nextAt = body.indexOf('@', at + 1);
    const end = nextAt < 0 ? body.length : nextAt;
    segments.push({ kind: 'text', text: body.slice(at, end) });
    cursor = end;
  }

  return segments.length ? segments : [{ kind: 'text', text: body }];
}

export function buildMentionTextSegments(
  text: string,
  mentions?: DeMessageMention[],
  members?: DeMember[]
): MentionTextSegment[] {
  const body = text || '';
  const candidates = mentionHighlightCandidates(mentions, members);

  if (!body && !candidates.length) return [];
  if (!candidates.length) return body ? [{ kind: 'text', text: body }] : [];

  if (mentions?.length) {
    const withSpan = mentions
      .filter(
        (m): m is DeMessageMention & { spanStart: number; spanEnd: number } =>
          typeof m.spanStart === 'number' &&
          typeof m.spanEnd === 'number' &&
          m.spanEnd > m.spanStart
      )
      .sort((a, b) => a.spanStart - b.spanStart);

    if (withSpan.length) {
      const segments: MentionTextSegment[] = [];
      let cursor = 0;
      for (const mention of withSpan) {
        if (mention.spanStart > cursor) {
          segments.push({ kind: 'text', text: body.slice(cursor, mention.spanStart) });
        }
        segments.push({ kind: 'mention', text: body.slice(mention.spanStart, mention.spanEnd) });
        cursor = mention.spanEnd;
      }
      if (cursor < body.length) {
        segments.push({ kind: 'text', text: body.slice(cursor) });
      }
      return segments.length ? segments : body ? [{ kind: 'text', text: body }] : [];
    }
  }

  return scanMentionSegments(body, candidates);
}
