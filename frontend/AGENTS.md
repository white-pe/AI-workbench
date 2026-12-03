# AGENTS.md — 前端（Vue 3 SPA）

处理 `frontend/` 内文件时与根目录 `AGENTS.md` 合并生效。产品语义与跨端名词见根文档 §2–§3。

---

## 1. 事实来源与协作原则

| 内容 | 位置 |
| --- | --- |
| 路由、代理、`VITE_*` 环境变量 | `vite.config.ts`、`.env.development.example` |
| 类型与 Store 契约 | `src/types/`、`src/store/` |
| API 客户端 | `src/api/`（与 `backend/src/linli_workbench/api/` 对齐） |
| 看板指标类型与映射 | `src/types/dashboard.ts`、`src/utils/dashboard*.ts`（6 个：`Overview` / `WorkflowExecution` / `DigitalWorkers` / `HumanInLoop` / `RiskCompliance` / `CollaborationFiles`） |
| 样式与设计令牌 | `src/styles/variables.scss`（主题色 `--de-primary` **#1F6FFF**）；看板共享 grid/class 见 `styles/_dashboard-overview.scss` |

**路径别名**：`@` → `frontend/src/`。

改交互或文案歧义时，对照根目录 `产品说明文档.md` 群组页相关章节；改 API 契约时同步 `src/api/` 与后端 API、README 接口速查。

---

## 2. 路由与入口

应用 `base` 为 `/`（`vite.config.ts`；历史 `/ai-workbench/` 已注释）。路由挂在 `layouts/AppShell.vue` 下，左栏 `LeftSidebar` 在各页共用。开发代理：`/workbench/api` → gateway（默认 `:8080`），`/api` → 后端直连 `:9001`，`/auth`、`/system` → gateway。

| 路径 | 路由名 | 说明 |
| --- | --- | --- |
| `/login` | `Login` | `views/login/index.vue`（`/auth` 登录、`/system/user/getInfo` 取用户信息） |
| `/` | `TaskGuide` | 任务引导页：`views/task-guide/`（须登录） |
| `/dashboard` | `Dashboard` | 数据看板：`views/dashboard/index.vue` |
| `/data-sources` | `DataSources` | 业务数据库列表：`views/data-sources/index.vue` |
| `/data-sources/new` | `DataSourceNew` | 新建业务库（与详情共用 `editor.vue`，`isCreateMode`） |
| `/data-sources/:id` | `DataSourceDetail` | 业务库详情与表结构只读（同上） |
| `/workbench` | — | 重定向到 `TaskGuide` |
| `/workbench/:id` | `Workbench` | 事件群组三栏：`views/workbench/index.vue` |

`meta.fullWidthMain` 为 true 时（任务引导）中间区占满，不展示右侧栏。

进入工作台后：`views/workbench/index.vue` 根据 `route.params.id` 切换当前事件；若本地列表无该 id 则尝试 `fetchEventDetail`（支持深链直达），失败则 **replace** 到列表首条。切换事件时会 `resetSessionRightPanel()` 重置右栏折叠与分栏高度。删除当前事件后若无其它事件，回到 `TaskGuide`。

---

## 3. 模块划分

```
frontend/src/
  layouts/AppShell.vue
  views/login/index.vue
  views/task-guide/                         # TaskGuidePanel、TaskGuideComposer、DataSourcePickerPopover
  views/data-sources/                       # index（列表）、create（新建）、detail（结构只读）
  components/data-sources/                  # SchemaPanel（新建/详情共用）
  composables/useDataSourceCreate.ts、useWorkbenchCapabilities.ts
  views/dashboard/
    index.vue                               # 六 Tab 壳；任务总览四区内联于此 + components/dashboard/overview/*
    WorkflowExecutionTab.vue
    DigitalWorkersTab.vue
    HumanInLoopTab.vue
    RiskComplianceTab.vue
    CollaborationFilesTab.vue
  views/workbench/index.vue                 # 路由同步 + WorkbenchShell
  composables/useComposerMention.ts
  components/workbench/                     # WorkbenchShell、SpaceDashboard、WorkflowGraph*、…
  components/layout/                        # LeftSidebar、CenterPanel、RightPanel、SidebarFolderSection
  components/messages/                      # MessageAgentCard、AgentStreamTimeline、HumanActionPanel、SendFileCard、…
  components/shared/                        # WorkflowTimeline、FileList、MemberList、MarkdownContent
  components/dashboard/                     # overview / workflow / digital-workers / human-in-loop / risk-compliance / collaboration-files
  styles/                                   # variables、surfaces、_dashboard-overview、messages、element-overrides
  utils/                                    # workbenchDisplay、dashboard*、responseTimeBuckets、mentionTargets、schemaDesigner、…
  api/                                      # events、auth、sse、files、workflows、dashboard、notifications、users、eventFolders、dataSources
  store/auth.ts、workbenchEvent.ts、workbenchUi.ts、notification.ts、eventFolders.ts
  utils/sessionIdentity.ts
  types/workbench.ts、types/dashboard.ts
```

工作台根容器映射 `--color-*` 局部令牌供子组件使用。

---

## 4. 实现进度与边界

| 区域 | 状态 |
| --- | --- |
| 任务引导页 | 选 Manager / Agent（受后端 catalog entitlement 过滤）、可选邀请协作者、任务描述；`TaskGuideComposer` 底部分组工具条（业务数据库 / 附件 / 成员 \| 风险监控 `riskMonitorMode` 关闭/严格/宽松，默认严格 \| 自动推进 `autoProceedEnabled` 默认关闭）；业务库：`DataSourcePickerPopover` 快速选库，「新建」跳转 `/data-sources/new?from=task-guide`（成功后 `pickDataSourceId` 回传自动选中），「查看结构」跳转 `/data-sources/:id`；无系统预置库；暂存附件上传与 commit、`submit-guide`（含 `dataSourceId`）后跳转工作台；`WorkbenchHeader` 只读展示审查模式与自动推进 |
| 业务数据库管理页 | 左栏「业务数据库」（`businessData` 门禁）→ `/data-sources`；列表 `el-table`；`/data-sources/new` 与 `/data-sources/:id` 共用 `editor.vue` + `SchemaPanel`（`readonly` 切换）；校验见 `utils/schemaDesigner.ts` |
| 数据看板页 | 左栏「数据看板」→ `/dashboard`；六 Tab 已接 API。**任务总览**（`event_overview`，四区内联 `index.vue` + `overview/*` 组件，API `GET /dashboard/overview`）、**工作流程**（`WorkflowExecutionTab`，四区，`dashboard-trio-grid`）、**数字员工**（四区；Agent 下钻 + `executionSummary`；`responseTimeBuckets` 五档含 `>15M`；协同三卡；运行中 UI 主题蓝）、**人机协同**（四区；`hitl-efficiency-grid`；超时待办 24h）、**风险合规**（四区；`kpi-card`、`dashboard-breakdown-grid`、`el-segmented` 7/30、`risk-blocking-duo`、Agent 榜 + 重复评估）、**协作与文件**（四区；`dashboard-kpi-grid`、`collaboration-efficiency-grid`、`collaboration-footer-duo`；大文件 10 MiB）。改口径时同步 `types/dashboard.ts` 与 `utils/dashboard*.ts` |
| 空间视图看板 | 工作台「空间」模式：`SpaceDashboard.vue`；数字员工状态、响应耗时、风险监控（`GET /dashboard/{event_id}`）；`workflowEdges` 条件分支分叉图 |
| 前端左栏 | 新建任务、数据看板、业务数据库（`businessData` 时）；`event-folders` API 可用时展示 `SidebarFolderSection`（`store/eventFolders.foldersEnabled`；失败则隐藏文件夹 UI）；进行中/已完成列表（组内 `updatedAt` 从新到旧）；会话重命名/删除；侧栏折叠与宽度拖拽；顶栏通知铃铛 + 抽屉；底栏 `SidebarUserFooter` 邮件开关 |
| 身份与通知 | `/login` 经 `/auth`、`/system/user/getInfo`；`store/auth` + `buildAuthHeaders()`；`AppShell` 经 `api/sse.ts` 连接 `GET .../users/me/notifications/stream`；`store/notification`（`notifyEmailEnabled`、`notifyCollabEmailEnabled`） |
| 前端中栏 | `CenterPanel` 消息流经 `visibleMessages` 排除 `kind=summary`；标题可重命名；**Worker** 卡 `AgentStreamTimeline` 交错展示 `streamParts`（`browser_use` / `send_file_to_user` 内联工具行后）；**Manager** 规划/澄清卡先正文（`MarkdownContent`）后 `processItems` 过程区（`AgentStreamStepRow`）；正文流式 CoPaw `message`（流式期隐藏协议 JSON；空时 Manager「规划中」、Worker「执行中」）；完成后保留 message 流（仅空时回退 summary）；`buildMentionTextSegments`；规划步骤 `workflowSpec.nodes[].mentions`；`messageTimeFormat.ts`、`eventMilestone.ts`；验收 CTA → `POST /events/{id}/accept`；仅 `completed` 输入只读；`ComposerMentionPopover` + `useComposerMention` |
| 前端右栏 | 成员 / 意图链 / 文件三区块 + 折叠与拖拽高度；`BrowserExecutionScreenshots` 仅在 `file.ingested` 或冷启动 `screenshot-access` 映射就绪后加载（ingest 前 loading、30s 超时或 `file.ingest_failed`；**不** `?path=` 抢跑）；`screenshotAccessByPath` 不写入 `detail.files`；文件列表排除 `browser_screenshot`；`FileList` 统一 `accessUrl`；预览 Dialog `append-to-body` + `align-center` |
| 前端事件加载 | `fetchEventDetail` 并行 `getEventCore` + `getEventMessages` + `getEventWorkflow` + `listFiles` + `listStagedFiles` + `listScreenshotAccess`；`getEvent`/`getEventLegacy` 保留 `?legacy=1` |
| 前端协议消费 | 每节点两条 `kind=agent`（`executionPhase` worker/converter，`linkedMessageId` 互指）；Worker 卡 `shouldUseRawTextPassthrough` + `MessageFileAttachments`/`SendFileCard`；Converter 卡 `displayText` + `HumanActionPanel`（**仅** `questionKind=flow_gate` 的 `confirm` 走 converter-only 续跑）；`converterPipeline=false` 历史 run 只读归档 |
| 消息时间线（展示） | 规划/澄清 Manager 单条；执行节点 Worker + Converter 两条（converter id `{workerId}-converter` 或 `-converter-r{N}`）；`protocolPayload.type` 驱动 UI；`planningMessageId` / store `activePlanMessageId` 指向可确认规划；旧 `kind=planning` 只读兼容 |
| Agent 文件与访问（UI） | 人类 UI 统一 `accessUrl`（不经 CoPaw token 直出浏览器） |

---

## 5. 技术与命令

- **框架**：Vue 3 `<script setup>`、Vue Router、Pinia、Element Plus、Sass。

```bash
cd frontend
npm install
npm run dev
npm run build
npm run test    # src/**/*.test.ts
```

**联调**：`cp .env.development.example .env.development`；gateway 模式 `VITE_API_BASE_URL=/workbench/api/v1`；直连后端可用 `/api/v1`（`vite.config.ts` 已代理 `/api` → `:9001`）。登录经 `/auth`、`/system`。

---

## 6. 前端操作顺序

1. **改路由或代理**：`src/router/index.ts`、`vite.config.ts`（`base`、dev server 代理）。
2. **扩展状态**：事件与消息 → `store/workbenchEvent.ts`；纯 UI → `store/workbenchUi.ts`；文件夹 → `store/eventFolders.ts`；登录 → `store/auth.ts`。
3. **改看板展示**：`views/dashboard/*Tab.vue` + `components/dashboard/` + `utils/dashboard*.ts` + `types/dashboard.ts`；口径变更须同步后端 metrics（见 `backend/AGENTS.md`）。
4. **改消息/协议 UI**：`components/messages/`、`utils/workbenchDisplay.ts`；与后端 `protocolPayload`、`streamParts` 契约对齐。
5. **改样式**：优先复用 `styles/_dashboard-overview.scss` 共享 class；主题色 `--de-primary`。
6. **改业务库 Schema UI**：`components/data-sources/SchemaPanel.vue`、`views/data-sources/editor.vue`、`utils/schemaDesigner.ts`；同步 `src/api/dataSources.ts` 与 README 接口速查。
