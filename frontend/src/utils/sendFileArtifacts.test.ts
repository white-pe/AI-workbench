import { describe, expect, it } from 'vitest';
import type { DeStreamPart } from '@/types/workbench';
import {
  COPAW_IMAGE_TOOL_OUTPUT,
  COPAW_TOOL_INPUT,
  COPAW_TOOL_OUTPUT
} from '@/test/fixtures/copawSendFile';
import {
  artifactRefFromSendFileBlock,
  collectSendFileNamesFromStreamParts,
  extractSendFileArtifactsFromPayload,
  extractSendFileNamesFromPayload
} from '@/utils/sendFileArtifacts';

describe('sendFileArtifacts', () => {
  it('extracts filename from file_path tool input', () => {
    expect(extractSendFileNamesFromPayload(COPAW_TOOL_INPUT)).toEqual(['declaration.docx']);
  });

  it('extracts filename from CoPaw file block array output', () => {
    expect(extractSendFileNamesFromPayload(COPAW_TOOL_OUTPUT)).toEqual(['declaration.docx']);
  });

  it('extracts artifact ref from copaw file block', () => {
    expect(extractSendFileArtifactsFromPayload(COPAW_TOOL_OUTPUT)).toEqual([
      {
        name: 'declaration.docx',
        artifactRef: 'local:/root/.copaw/workspaces/iGYgWJ/declaration.docx'
      }
    ]);
    expect(artifactRefFromSendFileBlock(COPAW_TOOL_OUTPUT[0])).toBe(
      'local:/root/.copaw/workspaces/iGYgWJ/declaration.docx'
    );
  });

  it('collects names from stream parts without duplication', () => {
    const parts: DeStreamPart[] = [
      {
        id: 'p1',
        type: 'tool_call',
        toolName: 'send_file_to_user',
        toolInput: COPAW_TOOL_INPUT,
        sequence: 1,
        at: '10:00'
      },
      {
        id: 'p2',
        type: 'tool_result',
        toolName: 'send_file_to_user',
        toolOutput: COPAW_TOOL_OUTPUT,
        sequence: 2,
        at: '10:01'
      }
    ];
    expect(collectSendFileNamesFromStreamParts(parts)).toEqual(['declaration.docx']);
  });

  it('extracts filename from CoPaw image block output', () => {
    expect(extractSendFileNamesFromPayload(COPAW_IMAGE_TOOL_OUTPUT)).toEqual([
      'homepage_screenshot.png'
    ]);
  });
});
