import type { DeFileItem } from '@/types/workbench';

export function fileItem(
  partial: Partial<DeFileItem> & Pick<DeFileItem, 'id' | 'name' | 'ext'>
): DeFileItem {
  return {
    who: 'Agent',
    when: 'now',
    size: '1 KB',
    source: 'artifact',
    ...partial
  };
}

export function deliverableFile(
  overrides: Partial<DeFileItem> & Pick<DeFileItem, 'id' | 'name'>
): DeFileItem {
  return fileItem({
    ext: 'doc',
    ...overrides
  });
}

export function screenshotFile(path: string, overrides: Partial<DeFileItem> = {}): DeFileItem {
  const name = overrides.name ?? path.split('/').pop() ?? 'screenshot.png';
  return fileItem({
    id: 'f-shot',
    name,
    ext: 'doc',
    artifactRef: `local:${path}`,
    description: 'browser_screenshot',
    ...overrides
  });
}
