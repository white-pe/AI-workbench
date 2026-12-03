import type { DeMember, DeMessageMention } from '@/types/workbench';
import { isCompleteMentionAt } from '@/utils/mentionTextBoundary';

const MANAGER_ALIASES = new Set(['manager', '经理']);

function memberIndex(members: DeMember[]): Array<{ name: string; member: DeMember }> {
  return members
    .filter((m) => m.name.trim())
    .map((member) => ({ name: member.name.trim(), member }))
    .sort((a, b) => b.name.length - a.name.length);
}

export function isHumanMember(member: DeMember): boolean {
  if (member.id.startsWith('u-')) return true;
  return member.tag === '用户';
}

function isManagerMember(member: DeMember, managerId?: string): boolean {
  if (isHumanMember(member)) return false;
  if (managerId && member.id === managerId) return true;
  const role = (member.role || '').toLowerCase();
  if (role.includes('manager') || member.role === 'Manager') return true;
  return (member.tag || '').toLowerCase() === 'manager';
}

function mentionFromMember(
  member: DeMember,
  displayName: string,
  managerId: string | undefined,
  spanStart?: number,
  spanEnd?: number
): DeMessageMention {
  let targetKind: DeMessageMention['targetKind'] = 'agent';
  if (isHumanMember(member)) {
    targetKind = 'user';
  } else if (isManagerMember(member, managerId)) {
    targetKind = 'manager';
  }
  return {
    targetKind,
    targetId: member.id,
    displayName,
    spanStart,
    spanEnd
  };
}

export function parseMentionsFromText(
  text: string,
  members: DeMember[],
  managerId?: string
): DeMessageMention[] {
  if (!text.includes('@')) return [];

  const indexed = memberIndex(members);
  const found: DeMessageMention[] = [];
  const seen = new Set<string>();

  for (let i = 0; i < text.length; i += 1) {
    if (text[i] !== '@') continue;
    const remainder = text.slice(i + 1);
    if (!remainder) continue;

    let matched: DeMessageMention | null = null;
    for (const { name, member } of indexed) {
      if (isCompleteMentionAt(remainder, name)) {
        const end = i + 1 + name.length;
        const key = `${i}:${end}`;
        if (seen.has(key)) break;
        seen.add(key);
        matched = mentionFromMember(member, name, managerId, i, end);
        break;
      }
    }

    if (!matched) {
      const tokenMatch = remainder.match(/^([^\s@，,。.;；!?！？\n]{1,32})/);
      if (tokenMatch && MANAGER_ALIASES.has(tokenMatch[1].toLowerCase())) {
        const token = tokenMatch[1];
        const managerMember = members.find((m) => isManagerMember(m, managerId));
        if (managerMember && isCompleteMentionAt(remainder, token)) {
          const end = i + 1 + token.length;
          const key = `${i}:${end}`;
          if (!seen.has(key)) {
            seen.add(key);
            matched = mentionFromMember(managerMember, token, managerId, i, end);
          }
        }
      }
    }

    if (matched) found.push(matched);
  }

  return found;
}

/** Delete draft-only `@` or `@ ` (no member name yet) in one backspace. */
export function findIncompleteMentionDeleteRange(
  text: string,
  caret: number
): { start: number; end: number } | null {
  if (caret <= 0) return null;
  const before = text.slice(0, caret);
  const match = before.match(/@\s*$/);
  if (!match || match.index === undefined) return null;
  return { start: match.index, end: caret };
}

/** When backspacing at end of a completed @name, delete the whole mention (and one trailing space). */
export function findAtomicMentionDeleteRange(
  text: string,
  caret: number,
  members: DeMember[],
  managerId?: string
): { start: number; end: number } | null {
  if (caret <= 0) return null;

  let nameEnd = caret;
  const swallowSpace = nameEnd > 0 && text[nameEnd - 1] === ' ';
  if (swallowSpace) nameEnd -= 1;

  let searchFrom = nameEnd - 1;
  while (searchFrom >= 0) {
    const at = text.lastIndexOf('@', searchFrom);
    if (at < 0) break;
    searchFrom = at - 1;

    const remainder = text.slice(at + 1, nameEnd);
    if (!remainder) continue;

    let matched = false;
    for (const { name } of memberIndex(members)) {
      if (remainder === name) {
        matched = true;
        break;
      }
    }

    if (!matched) {
      const tokenMatch = remainder.match(/^([^\s@，,。.;；!?！？\n]{1,32})$/);
      if (tokenMatch && MANAGER_ALIASES.has(tokenMatch[1].toLowerCase())) {
        const managerMember = members.find((m) => isManagerMember(m, managerId));
        matched = Boolean(managerMember);
      }
    }

    if (!matched) continue;

    const mentionEnd = at + 1 + remainder.length;
    if (nameEnd !== mentionEnd) continue;

    return { start: at, end: swallowSpace ? caret : mentionEnd };
  }

  return null;
}

export function mergeMentionsForSend(
  text: string,
  members: DeMember[],
  explicit: DeMessageMention[],
  managerId?: string
): DeMessageMention[] {
  if (explicit.length) return explicit;
  return parseMentionsFromText(text, members, managerId);
}

export function isPreExecutionStatusLabel(statusLabel?: string): boolean {
  return statusLabel === '草稿' || statusLabel === '建立任务中' || statusLabel === '待确认规划';
}
