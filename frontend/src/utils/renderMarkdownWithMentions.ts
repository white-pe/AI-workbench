import type { DeMember, DeMessageMention } from '@/types/workbench';
import { buildMentionTextSegments } from '@/utils/mentionTargets';
import { renderMarkdownToHtml } from '@/utils/renderMarkdown';

const PLACEHOLDER_RE = /@@LINLI_MENTION_(\d+)@@/g;

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function mentionPlaceholder(index: number): string {
  return `@@LINLI_MENTION_${index}@@`;
}

/** Markdown body with @ chips inlined after parse (placeholders survive GFM). */
export function renderMarkdownWithMentions(
  source: string,
  mentions?: DeMessageMention[],
  members?: DeMember[],
  markdownOptions?: { breaks?: boolean }
): string {
  const trimmed = source?.trim() ?? '';
  if (!trimmed) return '';
  const segments = buildMentionTextSegments(trimmed, mentions, members);
  if (!segments.some((s) => s.kind === 'mention')) return renderMarkdownToHtml(trimmed, markdownOptions);
  const chips = new Map<string, string>();
  let index = 0;
  let markdownSource = '';

  for (const segment of segments) {
    if (segment.kind === 'mention') {
      const token = mentionPlaceholder(index);
      index += 1;
      chips.set(token, `<span class="mention-chip">${escapeHtml(segment.text)}</span>`);
      markdownSource += token;
    } else {
      markdownSource += segment.text;
    }
  }

  let html = renderMarkdownToHtml(markdownSource, markdownOptions);
  for (const [token, chip] of chips) {
    html = html.split(token).join(chip);
  }
  html = html.replace(PLACEHOLDER_RE, '');
  return html;
}
