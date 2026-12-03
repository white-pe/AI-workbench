/** Character immediately after a complete @name must be absent or a mention boundary. */
export const MENTION_NAME_BOUNDARY_RE = /[\s@，,。.;；!?！？\n]/;

/** True when `remainder` begins with full `displayName` followed by boundary or end. */
export function isCompleteMentionAt(remainder: string, displayName: string): boolean {
  const name = displayName.trim();
  if (!name || !remainder.startsWith(name)) return false;
  if (remainder.length === name.length) return true;
  return MENTION_NAME_BOUNDARY_RE.test(remainder.charAt(name.length));
}
