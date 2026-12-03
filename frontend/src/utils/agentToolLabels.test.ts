import { describe, expect, it } from 'vitest';
import { resolveToolDisplayName } from '@/utils/agentToolLabels';

const COPAW_BUILTIN_TOOLS: Array<[string, string]> = [
  ['execute_shell_command', '执行命令'],
  ['read_file', '读文件'],
  ['write_file', '写文件'],
  ['edit_file', '编辑文件'],
  ['grep_search', '搜索内容'],
  ['glob_search', '匹配文件'],
  ['browser_use', '浏览器'],
  ['desktop_screenshot', '桌面截图'],
  ['view_image', '查看图片'],
  ['view_video', '查看视频'],
  ['send_file_to_user', '交付文件'],
  ['get_current_time', '获取时间'],
  ['set_user_timezone', '设置时区'],
  ['get_token_usage', 'Token 用量']
];

describe('resolveToolDisplayName', () => {
  it('maps CoPaw builtin tool names to Chinese labels', () => {
    for (const [toolName, label] of COPAW_BUILTIN_TOOLS) {
      expect(resolveToolDisplayName(toolName)).toBe(label);
    }
  });

  it('falls back to raw tool name when unmapped', () => {
    expect(resolveToolDisplayName('custom_plugin')).toBe('custom_plugin');
  });
});
