import type { DeMember } from '@/types/workbench';
import { sortMentionPickerMembers } from '@/utils/mentionTargets';

/** Characters that end an @-mention query (aligned with backend parse). */
const MENTION_QUERY_BREAK_RE = /[\s@，,。.;；!?！？\n]/;

export interface MentionSession {
  triggerStart: number;
  query: string;
  caret: number;
}

export function findMentionSession(text: string, caret: number): MentionSession | null {
  if (caret < 0 || caret > text.length) return null;
  const before = text.slice(0, caret);
  const at = before.lastIndexOf('@');
  if (at < 0) return null;

  const query = before.slice(at + 1);
  if (MENTION_QUERY_BREAK_RE.test(query)) return null;

  return { triggerStart: at, query, caret };
}

export function filterMembersForQuery(members: DeMember[], query: string): DeMember[] {
  const sorted = sortMentionPickerMembers(members);
  const q = query.trim().toLowerCase();
  if (!q) return sorted;
  return sorted.filter((m) => m.name.trim().toLowerCase().startsWith(q));
}

/** Show popover when @ session exists and there are candidates to pick. */
export function shouldShowMentionPopover(members: DeMember[], query: string): boolean {
  return filterMembersForQuery(members, query).length > 0;
}

export function replaceMentionInDraft(
  text: string,
  session: MentionSession,
  memberName: string
): { text: string; caret: number } {
  const token = `@${memberName} `;
  const next = `${text.slice(0, session.triggerStart)}${token}${text.slice(session.caret)}`;
  const caret = session.triggerStart + token.length;
  return { text: next, caret };
}
