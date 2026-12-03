export interface CaretCoordinates {
  top: number;
  left: number;
  height: number;
}

const MIRROR_ID = 'linli-textarea-caret-mirror';

function getMirror(): HTMLDivElement {
  let mirror = document.getElementById(MIRROR_ID) as HTMLDivElement | null;
  if (!mirror) {
    mirror = document.createElement('div');
    mirror.id = MIRROR_ID;
    document.body.appendChild(mirror);
  }
  return mirror;
}

function copyTextareaStyle(textarea: HTMLTextAreaElement, mirror: HTMLDivElement) {
  const style = window.getComputedStyle(textarea);
  const properties = [
    'boxSizing',
    'width',
    'fontFamily',
    'fontSize',
    'fontWeight',
    'fontStyle',
    'letterSpacing',
    'textTransform',
    'textIndent',
    'paddingTop',
    'paddingRight',
    'paddingBottom',
    'paddingLeft',
    'borderTopWidth',
    'borderRightWidth',
    'borderBottomWidth',
    'borderLeftWidth',
    'lineHeight',
    'textAlign',
    'direction',
    'wordBreak',
    'whiteSpace',
    'overflowWrap'
  ] as const;

  mirror.style.position = 'absolute';
  mirror.style.visibility = 'hidden';
  mirror.style.whiteSpace = 'pre-wrap';
  mirror.style.wordWrap = 'break-word';
  mirror.style.overflow = 'hidden';
  mirror.style.top = '0';
  mirror.style.left = '-9999px';
  mirror.style.zIndex = '-1';

  for (const prop of properties) {
    mirror.style[prop] = style[prop];
  }

  const width = textarea.clientWidth;
  if (width > 0) {
    mirror.style.width = `${width}px`;
  }
}

/**
 * Returns viewport-fixed coordinates for caret at `position` in a textarea (mirror div technique).
 */
export function getTextareaCaretCoordinates(
  textarea: HTMLTextAreaElement,
  position: number
): CaretCoordinates {
  const mirror = getMirror();
  copyTextareaStyle(textarea, mirror);

  const text = textarea.value;
  const safePos = Math.max(0, Math.min(position, text.length));

  mirror.replaceChildren();
  mirror.append(document.createTextNode(text.slice(0, safePos)));
  const caretSpan = document.createElement('span');
  caretSpan.textContent = '\u200b';
  mirror.append(caretSpan);
  mirror.append(document.createTextNode(text.slice(safePos)));

  const textareaRect = textarea.getBoundingClientRect();
  const lineHeight = parseFloat(window.getComputedStyle(textarea).lineHeight || '20') || 20;
  const caretTop = textareaRect.top + caretSpan.offsetTop - textarea.scrollTop;
  const caretLeft = textareaRect.left + caretSpan.offsetLeft - textarea.scrollLeft;

  return {
    top: caretTop,
    left: caretLeft,
    height: caretSpan.offsetHeight || lineHeight
  };
}
