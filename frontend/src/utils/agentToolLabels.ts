/** CoPaw / QwenPaw 工具名 → 时间线「工具 · …」中文展示标签。 */
const TOOL_DISPLAY_NAME_ZH: Record<string, string> = {
  execute_shell_command: '执行命令',
  read_file: '读文件',
  write_file: '写文件',
  edit_file: '编辑文件',
  grep_search: '搜索内容',
  glob_search: '匹配文件',
  browser_use: '浏览器',
  desktop_screenshot: '桌面截图',
  view_image: '查看图片',
  view_video: '查看视频',
  send_file_to_user: '交付文件',
  get_current_time: '获取时间',
  set_user_timezone: '设置时区',
  get_token_usage: 'Token 用量'
};

export function resolveToolDisplayName(toolName: string | undefined): string {
  const key = toolName?.trim();
  if (!key) return '未命名工具';
  return TOOL_DISPLAY_NAME_ZH[key] ?? key;
}
