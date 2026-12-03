import type { DeFileItem, DeMessageUserText } from '@/types/workbench';
export { isImageFile } from '@/utils/fileVisual';

export function fileItemsForUserMessage(
  message: DeMessageUserText,
  files: DeFileItem[]
): DeFileItem[] {
  const ids = message.fileIds ?? [];
  if (!ids.length) return [];
  const byId = new Map(files.map((file) => [file.id, file]));
  return ids.map((id) => byId.get(id)).filter((file): file is DeFileItem => !!file);
}
