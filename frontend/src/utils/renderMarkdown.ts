import DOMPurify from 'dompurify';
import { marked, type Tokens } from 'marked';

let configured = false;

const BARE_URL_RE = /^(?:https?:\/\/|ftp:\/\/|www\.)[^\s<]+/i;
const CJK_URL_BOUNDARY_RE = /[，。！？；：、（）【】《》“”‘’]/u;

function tokenizeBareUrlBeforeCjkPunctuation(src: string): Tokens.Link | false {
  const match = BARE_URL_RE.exec(src);
  if (!match) return false;

  const candidate = match[0];
  const boundary = candidate.search(CJK_URL_BOUNDARY_RE);
  if (boundary <= 0) return false;

  const raw = candidate.slice(0, boundary);
  const href = /^www\./i.test(raw) ? `http://${raw}` : raw;
  return {
    type: 'link',
    raw,
    text: raw,
    href,
    tokens: [{ type: 'text', raw, text: raw }]
  };
}

function configureMarked(): void {
  if (configured) return;
  configured = true;

  marked.use({
    gfm: true,
    breaks: false,
    tokenizer: {
      url(src: string): Tokens.Link | false {
        return tokenizeBareUrlBeforeCjkPunctuation(src);
      }
    },
    renderer: {
      link({ href, title, tokens }: Tokens.Link): string {
        const text = this.parser.parseInline(tokens);
        const titleAttr = title ? ` title="${title.replace(/"/g, '&quot;')}"` : '';
        const safeHref = href ?? '';
        return `<a href="${safeHref}"${titleAttr} target="_blank" rel="noopener noreferrer">${text}</a>`;
      }
    }
  });
}

const SANITIZE_OPTIONS = {
  USE_PROFILES: { html: true },
  ADD_ATTR: ['target', 'rel'],
  RETURN_TRUSTED_TYPE: false
};

/** Parse Markdown (GFM) and return sanitized HTML safe for `v-html`. */
export function renderMarkdownToHtml(source: string, options?: { breaks?: boolean }): string {
  const trimmed = source?.trim() ?? '';
  if (!trimmed) return '';

  configureMarked();
  const raw = marked.parse(trimmed, { async: false, breaks: options?.breaks ?? false }) as string;
  return DOMPurify.sanitize(raw, SANITIZE_OPTIONS) as string;
}
