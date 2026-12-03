// @vitest-environment happy-dom

import { describe, expect, it } from 'vitest';
import { renderMarkdownToHtml } from './renderMarkdown';

describe('renderMarkdownToHtml', () => {
  it('stops bare URL links before Chinese punctuation', () => {
    const html = renderMarkdownToHtml(
      '已成功打开 https://www.baidu.com，页面完整加载（含导航栏、搜索框、热搜榜单等），截图已保存。'
    );

    expect(html).toContain(
      '<a href="https://www.baidu.com" target="_blank" rel="noopener noreferrer">https://www.baidu.com</a>，页面完整加载'
    );
  });

  it('keeps explicit Markdown links unchanged', () => {
    const html = renderMarkdownToHtml('[百度](https://www.baidu.com，页面)');

    expect(html).toContain('href="https://www.baidu.com，页面"');
    expect(html).toContain('>百度</a>');
  });
});
