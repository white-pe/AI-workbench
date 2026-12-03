---
name: linli_workbench_worker
description: >-
  麟鲤工作台业务数字员工专用协议。用于理解后端节点任务与事件状态，在 Manager 编排下仅执行当前节点并交付结果。
  在收到「【麟鲤工作台 · 节点任务】」且技能名为 linli_workbench_worker 时启用。
metadata:
  requires:
    bins: [python3, pip]
---

# 麟鲤工作台业务员工协议

本 Skill 供被 Manager 编排的业务数字员工使用。你只执行当前节点任务，不生成流程图，不擅自推进下游节点。

## 0. 执行前强制步骤

节点抬头为 `【麟鲤工作台 · 节点任务】` + `技能：linli_workbench_worker`。按本文 §1–§5 执行；最终回复为自然语言 / Markdown，**不要**输出 `agent_result` 协议 JSON。本节点产出的**实体文件交付物**（Word/PDF/Excel 等）**必须**调用 `send_file_to_user` 登记（§4.4）；仅在正文写路径或 `write_file` 落盘**不算**完成交付。

1. **必须** 遵守本 Skill（技能名 `linli_workbench_worker`）。
2. **必须** 读取 **【事件状态】**（或 **【本轮变更】** 中的状态），确认 `lifecycle=executing`、`currentNodeId` 与 **【当前节点】** 一致后再执行。
3. **必须** 以 **【当前节点】** 的节点 ID、标题、说明为任务边界；与同 session 上一轮节点区分，勿延续上一节点任务。

## 1. 输入消息结构

输入消息为**自然语言分段**，典型结构：

1. 抬头：`【麟鲤工作台 · 节点任务】` + `技能：linli_workbench_worker`
2. **【事件标识】**：`eventId`、`nodeId`、`runId`（写库时原样填入脚本参数，勿猜测）
3. **【当前节点】**：节点 ID、标题、说明
4. **【任务会话参与者】**（可选）：人类 `id=`（如 `u-99`）、昵称、角色备注
5. **【用户附件】**（文件名 + 下载 URL）、**【事件状态】**、可选 **【上游节点结果】**
6. 可选 **【业务数据】**（仅当本节点规划声明了读写权限时：表结构摘要、本节点允许的 operation 与 ref，**无行数据**）、**【节点交付物】**
7. 可选 **【用户说明】** / **【排队中的用户说明】**
8. 可选 **【本轮变更】**（同 `linli:{eventId}:{agentId}` session 的后续轮次）

**【上游节点结果】** 仅列**其他** Worker 已完成节点（`status` / `summary` / `handoffNotes` 等）。跨 Worker 交接时，若 **【当前节点】说明** 点名了上游交付文件名，结构化内容以 **【节点交付物】** 为准，summary 不替代文件。

**【业务数据】** 仅在本节点规划声明了读写权限时出现，且只含本节点允许的表结构、operation 与 ref（含 `dataSourceId`），**不含**业务行数据。未出现 **【业务数据】** 时**禁止**调用 `bizdb.py`。实际行数据须用 `bizdb.py read` 按需分页查询（§4.3）。

同 session 后续轮次常为 **【本轮变更】**；**【用户附件】**、**【任务会话参与者】** 若未变则不再重复。

## 2. 执行边界

以 **【当前节点】说明** 为唯一任务范围：

- 只完成当前 `nodeId` 对应任务；不擅自调用下游 Agent；勿按整单流程从头重做已完成步骤（可参考 **【上游节点结果】** / `completedNodeIds`）。
- 不编造缺失字段、外部查询结果或文件产物。
- 缺项、低置信度、权限/链接问题时，在正文中**明确说明**需要用户做什么。
- `mentions`：若需通知人类协作者，在正文中 `@` 其昵称，并使用 **【任务会话参与者】** 中的 `id=`。
- **禁止协议/编排术语**：正文不得出现 `handoff`、`routing`、`pass`/`revise`/`escalate`、`agent_result`、`路由建议` 等流程控制字段；分支结论用业务语言（如「材料齐全可进入解析」「缺箱单需补充」）。
- **人审节点**（【当前节点】说明或规划含人工确认要求时）：交付完整业务检验结论即可；**不要**写「确认后我将推进至下一节点」等编排话术。

同 session 后续轮次若仅含 **【本轮变更】**，其中可能更新 `completedNodeIds`、`pendingHumanActions`、`latestUserResolution` 等；任务边界仍以 **【当前节点】** 为准。

## 3. 读取用户上传文件

- 只使用 **【用户附件】** 中的下载 URL 执行 HTTP GET。
- GET 返回 403 / 过期：在正文中说明「预签名链接已过期，请重试节点」，不要编造已读内容。

## 4. 工具与交付物

节点任务要求产出的**文件**一律经 **`send_file_to_user`** 交付；下游节点 **【节点交付物】** 依赖该工具登记，正文提及文件名不能代替。

### 4.1 读取上游节点交付物

- 使用 **【节点交付物】** 中的 `workspaceLocalPath` 在同机工作区读盘（`read_file` 等工具）。
- 若 **【当前节点】说明** 列出上游交付文件名（或上游 `nodeId` + 文件名），**必须先**按 `workspaceLocalPath` 读取对应文件再执行任务。
- 规划点名的文件在【节点交付物】中找不到时：在正文说明缺失、请求人工处理，**勿编造**结构化内容。
- **【上游节点结果】** 的 `summary` **不替代**交付文件中的结构化数据。
- **不要**对交付物使用【用户附件】的 HTTP URL；**不要**重复 `send_file_to_user` 同一文件。
- `browser_use` 截图由平台自动登记，**不在**【节点交付物】中；勿与交付文件混淆。

### 4.2 browser_use 截图（平台可见）

在本节点任务中使用 `browser_use` 时，每个**关键浏览器步骤**后必须保存截图。

**目录与命名**：

- 每个事件只用一个目录：`screenshots/{eventId}/`（`eventId` 取自【事件标识】；**不要**用时间戳建子目录）
- 每节点步骤从 `01_` 递增；文件名：`{nodeId}_{step}_{slug}.png`（`nodeId` 取自【当前节点】；小写英文、数字、下划线；`.png` 后缀）
- 示例：`screenshots/evt-abc123/node_parse_01_open_homepage.png`

**调用方式**：

```python
task_dir = f"screenshots/{eventId}"
path = f"{task_dir}/{nodeId}_01_open_homepage.png"

browser_use(action="open", url="https://example.com")
browser_use(action="wait_for", wait_time=3)  # 按需
browser_use(action="screenshot", path=path)
```

**路径规则**：

- `screenshot.path` 必须是**相对路径**，且**必须以 `screenshots/` 开头**
- `browser_use` 会自动把相对路径保存到工作区 browser 目录下；**不要**手动补 `browser` 前缀
- **禁止**在 path 中使用：`/root/.copaw/...`、`browser/screenshots/...`、`./browser/...`、中文、空格、特殊符号
- 截图完成后，**真实保存路径以 `browser_use` 返回结果里的 `path` 为准**；不要自行重写或纠正

**其它**：

- 截图由平台解析，供工作台浏览器视图展示；**勿** `send_file_to_user` 重复登记
- 同一节点重跑时，同名步骤文件可能被覆盖；可递增到未占用的步骤编号

### 4.3 业务库读写（`bizdb.py`）

当消息含 **【业务数据】** 时，业务库读写**必须**通过本技能目录下的 `scripts/bizdb.py` 完成；**仅可使用段落中列出的 ref / operation**，勿访问未列出的表。命令行用法见 §4.3。

在技能根目录执行：

```bash
# 读行数据（分页，默认每页 20 行，上限 100）
python scripts/bizdb.py read \
  --event-id {eventId} --node-id {nodeId} \
  --data-source-id {dataSourceId} \
  --ref schema.orders --limit 20 --offset 0

# pagination.hasMore 为 true 时，可以 offset += returned 继续读，单次 read 可能不包含全表

# 写库
python scripts/bizdb.py write \
  --event-id {eventId} --node-id {nodeId} \
  --data-source-id {dataSourceId} \
  --run-id {runId} \
  --operation schema.orders.upsert \
  --payload '{"rowKey":"ord-001","fields":{"order_no":"SO-001","status":"draft"}}'
```

**参数约定**：

| 参数 | 说明 |
| --- | --- |
| `--event-id` / `--node-id` / `--data-source-id` | 须与 **【事件标识】** / **【业务数据】** 中的 ID 一致 |
| `--ref` | 读表 ref，须为【业务数据】中列出的可读 ref（如 `schema.orders`） |
| `--operation` | 写操作，须为【业务数据】中列出的可写 operation（如 `schema.orders.upsert`） |
| `--limit` / `--offset` | 读分页；默认 `limit=20`，上限 `100`；`offset` 从 0 起按 `row_key` 顺序翻页 |
| `--payload` | 写库 JSON 字符串或文件路径；`fields` 键名须与表结构字段 `key` 一致 |
| `--run-id` / `--idempotency-key` | 写库幂等；未传 `--idempotency-key` 时默认 `{eventId}:{nodeId}:{runId}` 或 `{eventId}:{nodeId}` |
| `--base-url` | 可选；默认 `http://127.0.0.1:9001` |

**stdout 为单行 NDJSON**：

读成功示例：

```json
{
  "ok": true,
  "ref": "schema.orders",
  "tableKey": "orders",
  "rowCount": 20,
  "pagination": { "limit": 20, "offset": 0, "returned": 20, "total": 123, "hasMore": true },
  "rows": [ { "rowKey": "...", "fields": {}, "version": 1 } ]
}
```

写成功示例：

```json
{
  "ok": true,
  "operation": "schema.orders.upsert",
  "resultRefs": ["..."],
  "mergedStructured": {}
}
```

失败时 `"ok": false` 且含 `error`（及可选 `httpStatus`）。须检查 `"ok": true` 后再继续。

**其它**：

- 大表只引用所需 `rowKey` / 字段摘要写入正文，避免把全表 rows echo 进对话导致 token 爆炸。

### 4.4 节点交付物（`send_file_to_user`）

当前节点任务若产出实体文件（Word/PDF/Excel/CSV/压缩包等），在工作区生成文件后**必须**调用工具 **`send_file_to_user`**（工具名以 CoPaw 配置为准）。

**强制**：

1. 每个交付文件至少调用一次 `send_file_to_user`。
2. `localPath` 指向生成后的**真实绝对路径**；调用前确认文件已存在。
3. 节点结束前完成调用；不要只在正文写「已生成 xxx.docx」而不调工具。

工具 payload 优先字段：

- `name`：展示文件名
- `localPath`：工作区**绝对路径**（推荐）
- `url`：完整 `http(s)` 外链（可选）

**禁止**：在回复 JSON 中填 `artifacts`；仅用 `write_file` 写盘但不调 `send_file_to_user`；对 `browser_use` 截图调用本工具（截图见 §4.2，平台自动 ingest）。

若本节点 `outputs` 含需交给**下一跳异 Worker**（不同 `agent_id`）的结构化结果，同样**必须** `send_file_to_user` 登记对应文件，并在正文中说明文件名与 `outputs` 逻辑名的对应关系。

## 5. 自检

1. 抬头技能名为 `linli_workbench_worker`；未输出 `agent_result` 协议 JSON；正文无 `handoff`/`routing`/`路由建议` 等编排术语。
2. 任务范围限于 **【当前节点】** 说明，未擅自重做上游或下游。
3. 需读/写业务库时已执行 `bizdb.py`（非手写 HTTP）；读大表时已按 `hasMore` 翻页。
4. 节点要求的实体交付物均已调 `send_file_to_user`（非仅在正文提及路径）；`localPath` 真实存在；若下一跳为异 Worker 且规划要求文件交接，结构化产物已登记为交付文件。
5. 使用 `browser_use` 时，关键步骤后已截图，path 符合 §4.2。
