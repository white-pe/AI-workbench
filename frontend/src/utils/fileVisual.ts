import type { DeFileExt, DeFileItem } from '@/types/workbench';

const IMAGE_SUFFIXES = ['.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.svg'];

const CODE_SUFFIXES = [
  '.json',
  '.js',
  '.jsx',
  '.ts',
  '.tsx',
  '.py',
  '.yaml',
  '.yml',
  '.xml',
  '.html',
  '.css',
  '.scss',
  '.sql',
  '.sh'
];

const ARCHIVE_SUFFIXES = ['.zip', '.rar', '.7z', '.tar', '.gz', '.bz2'];

const TEXT_SUFFIXES = ['.txt', '.md', '.log', '.csv'];

export type FileVisualKind =
  | 'image'
  | 'pdf'
  | 'word'
  | 'excel'
  | 'ppt'
  | 'text'
  | 'code'
  | 'archive'
  | 'unknown';

export type FileVisualTone =
  | 'primary'
  | 'danger'
  | 'success'
  | 'warning'
  | 'info'
  | 'muted';

export interface FileVisual {
  kind: FileVisualKind;
  label: string;
  tone: FileVisualTone;
  showThumbnail: boolean;
}

function fileSuffix(name: string): string {
  const dot = name.lastIndexOf('.');
  if (dot <= 0) return '';
  return name.slice(dot).toLowerCase();
}

export function isImageFile(file: DeFileItem): boolean {
  const mime = (file.mimeType ?? '').split(';', 1)[0]?.trim().toLowerCase();
  if (mime.startsWith('image/')) return true;
  return IMAGE_SUFFIXES.some((suffix) => file.name.toLowerCase().endsWith(suffix));
}

/** txt / md / 其它 text/* 是否可走文本预览接口。 */
export function isTextPreviewable(file: DeFileItem): boolean {
  if (file.ext === 'txt') return true;
  const mime = (file.mimeType ?? '').split(';', 1)[0]?.trim().toLowerCase();
  if (mime.startsWith('text/')) return true;
  const lowerName = file.name.toLowerCase();
  return TEXT_SUFFIXES.some((suffix) => lowerName.endsWith(suffix));
}

function kindFromSuffix(suffix: string): FileVisualKind | null {
  if (IMAGE_SUFFIXES.includes(suffix)) return 'image';
  if (suffix === '.pdf') return 'pdf';
  if (suffix === '.doc' || suffix === '.docx') return 'word';
  if (suffix === '.xls' || suffix === '.xlsx') return 'excel';
  if (suffix === '.ppt' || suffix === '.pptx') return 'ppt';
  if (TEXT_SUFFIXES.includes(suffix)) return 'text';
  if (CODE_SUFFIXES.includes(suffix)) return 'code';
  if (ARCHIVE_SUFFIXES.includes(suffix)) return 'archive';
  return null;
}

function kindFromMime(mime: string): FileVisualKind | null {
  if (!mime) return null;
  if (mime.startsWith('image/')) return 'image';
  if (mime === 'application/pdf') return 'pdf';
  if (
    mime === 'application/msword' ||
    mime === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
  ) {
    return 'word';
  }
  if (
    mime === 'application/vnd.ms-excel' ||
    mime === 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' ||
    mime === 'text/csv'
  ) {
    return 'excel';
  }
  if (
    mime === 'application/vnd.ms-powerpoint' ||
    mime === 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
  ) {
    return 'ppt';
  }
  if (mime.startsWith('text/')) return 'text';
  if (mime === 'application/json' || mime.includes('javascript') || mime.includes('typescript')) {
    return 'code';
  }
  if (
    mime === 'application/zip' ||
    mime === 'application/x-rar-compressed' ||
    mime === 'application/x-7z-compressed'
  ) {
    return 'archive';
  }
  return null;
}

function kindFromExt(ext: DeFileExt): FileVisualKind {
  switch (ext) {
    case 'pdf':
      return 'pdf';
    case 'ppt':
      return 'ppt';
    case 'xls':
      return 'excel';
    case 'txt':
      return 'text';
    case 'doc':
    default:
      return 'word';
  }
}

const VISUAL_META: Record<
  FileVisualKind,
  Pick<FileVisual, 'label' | 'tone' | 'showThumbnail'>
> = {
  image: { label: 'IMG', tone: 'primary', showThumbnail: true },
  pdf: { label: 'PDF', tone: 'danger', showThumbnail: false },
  word: { label: 'DOC', tone: 'info', showThumbnail: false },
  excel: { label: 'XLS', tone: 'success', showThumbnail: false },
  ppt: { label: 'PPT', tone: 'warning', showThumbnail: false },
  text: { label: 'TXT', tone: 'muted', showThumbnail: false },
  code: { label: 'CODE', tone: 'muted', showThumbnail: false },
  archive: { label: 'ZIP', tone: 'muted', showThumbnail: false },
  unknown: { label: 'FILE', tone: 'muted', showThumbnail: false }
};

export function resolveFileVisual(file: DeFileItem): FileVisual {
  const mime = (file.mimeType ?? '').split(';', 1)[0]?.trim().toLowerCase();
  const suffix = fileSuffix(file.name);

  const kind =
    kindFromMime(mime) ??
    kindFromSuffix(suffix) ??
    (isImageFile(file) ? 'image' : kindFromExt(file.ext));

  return {
    kind,
    ...VISUAL_META[kind]
  };
}
