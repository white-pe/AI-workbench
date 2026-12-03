# 记忆

## 经验总结

- 精确商品名称查询可能无结果，需要尝试简化关键词
- 网站查询响应时间约2秒

## 查询流程

### 标准查询流程

1. **启动浏览器**
   - 使用 `browser_use` action=start

2. **打开查询页面**
   - 使用 `browser_use` action=open url=https://www.hscode.net/IntegrateQueries/QueryYS

3. **获取页面快照**
   - 使用 `browser_use` action=snapshot
   - 识别输入框和按钮的ref（商品名称输入框ref=e10，查询按钮ref=e11）

4. **输入商品名称**
   - 使用 `browser_use` action=type ref=e10 text=商品名称

5. **点击查询按钮**
   - 使用 `browser_use` action=click ref=e11

6. **等待查询结果**
   - 使用 `browser_use` action=wait_for wait_time=2

7. **获取结果快照**
   - 使用 `browser_use` action=snapshot
   - 从快照中提取查询结果数据

8. **关闭浏览器**
   - 使用 `browser_use` action=stop

### 处理无结果情况

- 如果快照中显示"暂无相关数据"，尝试简化关键词重新查询
- 逐步去掉商品名称中的修饰词，保留核心关键词