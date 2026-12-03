export const COPAW_DECLARATION_PATH = '/root/.copaw/workspaces/iGYgWJ/declaration.docx';

export const COPAW_TOOL_INPUT = { file_path: COPAW_DECLARATION_PATH };

export const COPAW_TOOL_OUTPUT = [
  {
    type: 'file',
    source: { type: 'url', url: `file://${COPAW_DECLARATION_PATH}` },
    filename: 'declaration.docx'
  },
  { type: 'text', text: 'File sent successfully.' }
] as const;

export const COPAW_IMAGE_PATH =
  '/root/.copaw/workspaces/default/browser/homepage_screenshot.png';

export const COPAW_IMAGE_TOOL_OUTPUT = [
  {
    type: 'image',
    source: { type: 'url', url: `file://${COPAW_IMAGE_PATH}` }
  },
  { type: 'text', text: 'File sent successfully.' }
] as const;
