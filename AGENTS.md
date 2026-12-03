# AGENTS.md — 麟鲤 AI 工作台协作指南

本文档供人机协作时使用：说明**事实来源**、**代码落点**、**当前实现边界**以及**操作顺序**。产品、架构、后端与 Manager/LangGraph 编排细节统一收敛到根目录产品说明文档，避免多份文档互相漂移。

**嵌套指令**：`frontend/AGENTS.md` 与 `backend/AGENTS.md` 分别承载前端与后端专用落点、实现边界与操作顺序；处理对应目录内文件时自动与本文合并，更具体的子目录指令优先生效。

---

## 1. 仓库内的事实来源

| 内容 | 位置 |
| --- | --- |
| 项目入口、启动命令、接口速查 | `README.md` |
| 生产发版（Nginx / Nacos / 验收） | `deploy/README.md`、`deploy/nginx/llmind-sandbox.conf` |
| 产品说明、核心流程、系统架构、后端技术设计、Manager/LangGraph 编排方案 | `产品说明文档.md` |
| **前端实现** | `frontend/src/`（详见 `frontend/AGENTS.md`） |
| **后端实现** | `backend/src/linli_workbench/`（详见 `backend/AGENTS.md`） |
| **Agent 示例与协议** | `copaw/`（`copaw/skills/` 协议模板；`copaw/agent_examples/` 示例工作区，非运行时依赖） |

**协作原则**：交互、状态、后端契约或文案有歧义时，优先对照产品说明文档中「群组聊天页、生命周期、系统技术架构、后端技术架构、Manager/LangGraph 编排」等相关章节；若文档与代码不一致，应**改代码或改文档并注明决策**，避免口头约定漂移。

---

## 2. 产品一句话

**企业级多数字员工协作平台**：选人并描述任务 → 进入**事件群组界面（三栏）** → **Manager** 展示思考与**规划** → 用户**确认**后各 **Agent** 按意图链执行 → Manager **总结并提醒验收**。

**当前 Demo**：前端为 Vue 3 SPA（`/login` 对接 Linli-auth；任务引导、事件三栏工作台、独立数据看板页；工作台「空间」视图展示单事件运营看板）；业务 REST/SSE 默认 `VITE_API_BASE_URL=/workbench/api/v1`（经 gateway），本地亦可直连 `VITE_API_BASE_URL=/api/v1`；经 **linli-gateway → linli-aibridge** 反代 FastAPI；后端为 FastAPI + 事件 MySQL 增量持久化（`DATABASE_URL`；JSON 仅作迁移导入）/ LangGraph 编排 / 混合文件存储（本地 staging 快路径 + 可选异步 OSS，`file.ingested` 不等待 OSS）；可选 `LINLI_AIBRIDGE_API_KEY` 防公网直连 `:9001`；**须配置 `QWENPAW_BASE_URL`** 后 Agent 节点经目录中的 `qwenpawAgentId` 调用 CoPaw，并经 SSE 推送流式执行片段。

---

## 3. 核心名词（与类型 / Store 对齐）

- **事件（Event）**：一次协作实例；类型 `DeEventSummary`，路由参数 `:id` 对应 `event.id`。
- **Manager / Agent**：编排与业务角色；目录来自后端 `managers` / `agents` API（可按用户 `workbench_user_catalog_entitlements` 过滤，迁移 `014`）；**人类协作者**经 `workbench_event_participants` 与 `GET /users` 邀请，右栏成员池含创建者、协作者与数字员工（`mentionable` 由 `mention_targets` 计算）。
- **意图推理链**：右栏「工作流程」区块（`WorkflowTimeline`），时间线 + 卡片形态。
- **右栏分区**：成员 / 意图链 / 文件三区块（`sessionRightPanelLayout` 管折叠与高度）；类型 `DeRightTabId` 仍保留于 `types/workbench.ts` 供兼容，UI 已不再用 Tab 切换。
- **WorkflowSpec**：Manager 生成的受约束编排参数；后端校验、版本化并编译为可执行图，详见产品说明文档技术附录。
- **事件生命周期（lifecycle）**：`draft` → `establishing` → `awaiting_confirmation` → `executing` → `awaiting_acceptance` → `completed`；状态机见 `domain/state_machine.py`，验收资格与规划错误解析见 `domain/execution_state.py`；列表/摘要仍暴露兼容字段 `acceptanceEligible`。

---

## 4. 仓库顶层划分

```
linli-ai-workbench/
  frontend/                 # Vue 3 SPA → frontend/AGENTS.md
  backend/                  # FastAPI 后端 → backend/AGENTS.md
  copaw/                    # CoPaw 协议 Skill（skills/）与示例工作区（agent_examples/）
  deploy/                   # 生产 Nginx 片段、发版清单、验收脚本
  README.md
  AGENTS.md
  产品说明文档.md
```

---

## 5. 跨端实现要点（索引）

端到端特性按落点拆分，细节见各子目录 `AGENTS.md` §实现进度：

| 主题 | 前端 | 后端 |
| --- | --- | --- |
| 任务引导 / 审查模式 / 自动推进 | `views/task-guide/` | `workflow_service.py`（`maybe_auto_confirm_planning`）、`domain/auto_proceed.py` |
| 数据看板六 Tab | `views/dashboard/` | `dashboard_service.py` + `*_metrics.py` + `*_dashboard_record.py`（任务总览无 record，现场聚合） |
| 工作台三栏 / 协议展示 | `views/workbench/`、`components/messages/` | `services/orchestration/`、协议解析 |
| 身份 / 通知 / SSE | `store/auth.ts`、`api/sse.ts` | `core/request_context.py`、通知表与推送 |
| Manager 规划与 converter 管线 | `MessageAgentCard`、`HumanActionPanel` | `manager_converter_service.py`、`copaw/skills/` |
| 文件访问与截图 | `accessUrl`、`BrowserExecutionScreenshots` | `file_access_service.py`、ingest、`screenshot-access` |
| 目录可见性 | 任务引导 / 侧栏选人 | `catalog_entitlement_service.py`（`014`） |
| 业务数据库 | `dataSources.ts`、`views/data-sources/`、`SchemaPanel`、`DataSourcePickerPopover`；`POST /events/reads`、`POST /events/writes`（`schema.{table}.upsert`） | `DATABASE_URL`：`workbench_schema_records`（FK→`workbench_data_sources`）、`schema_json`；`GET/POST /data-sources`；Worker 技能 `copaw/skills/linli_workbench_worker/`（`bizdb.py`） |

后续建议优先：LangGraph Postgres checkpoint、Redis / 多实例 SSE 广播、执行中 @ 直聊（`direct_agent`）、并行节点与子图、Matrix 适配、外部库 `kind=external` 写回。

---

## 6. 给 AI / 协作者的操作顺序建议

0. **Git 协作**：合并前同步 `main`、在功能分支开发、提 MR 前跑测试；分支命名、推送、冲突处理与勿提交项见 `README.md`「Git 协作指南」。
1. **改交互或副本**：先对照产品说明文档中群组页与消息生命周期描述。
2. **改路由或默认事件**：同步更新 `frontend/src/router/index.ts`（含 `/dashboard`）、`vite.config.ts`（`base`、代理端口）与 `backend/tests/fixtures/events/`（MySQL 种子事件）。
3. **扩展状态**：事件与消息优先 `workbenchEvent`，纯 UI 放 `workbenchUi`（见 `frontend/AGENTS.md`）。
4. **改后端契约**：同步检查 `backend/src/linli_workbench/api/`、前端 `frontend/src/api/` 以及 README 中的接口速查；看板指标口径见 `backend/AGENTS.md` 与 `frontend/AGENTS.md` 对应 utils/types。
5. **改 Manager / LangGraph / WorkflowSpec 语义**：先更新产品说明文档技术附录，再落实后端编排与前端展示。
6. **联调**：同时启动 **linli-gateway / linli-aibridge / linli-auth / linli-system**（`linli-cloud-plus`，gateway 默认 `:8080`）与 `cd backend && uv run linli-workbench --env dev`（`:9001`，建议 `LINLI_AIBRIDGE_API_KEY` 与 aibridge 全局 `apiKey` 对齐）；`cd frontend && cp .env.development.example .env.development && npm run dev`；业务 API/SSE 经 `/workbench/api/v1`，登录经 `/auth`、`/system`。生产发版见 `deploy/README.md`。

---

## 7. 非目标（当前阶段）

- 完整多租户 RBAC、Matrix 全量接入（当前已接 Linli-auth 登录与 gateway 鉴权，非独立 IAM 产品）。
- PostgreSQL / Redis 的生产部署（事件已可选 MySQL；OSS 文件后端已可在 Demo 中切换）。
- 完整 LangGraph 运行时与复杂动态改图能力。
- 真实企业数据或密钥写入仓库。

---

## 8. 默认身份约定

前端经 Linli-auth 登录后，`store/auth` 将 `userId` 写入 `localStorage` 并由 `buildAuthHeaders()` 附带 `X-Linli-User-Id`；HTTP 请求无服务端默认回退（`core/request_context.py`）。`LINLI_DEFAULT_USER_ID` 仅用于遗留数据/迁移脚本；不要在业务逻辑中写死用户 ID。

勿将密钥或真实企业数据写入 Mock / `data/` / 示例工作区；演示数据保持明显虚构。

*文档版本：2026-06-17 — 嵌套 AGENTS.md 已与代码对齐复核；业务数据库为自定义 Schema（迁移 017/018，行数据 `workbench_schema_records`）；任务引导须用户选/建库；已接 linli-gateway / linli-aibridge 反代、Linli-auth 登录与 `LINLI_AIBRIDGE_API_KEY`；任务引导 `riskMonitorMode` + `autoProceedEnabled`；目录 entitlement（`014`）；生产拓扑见 `deploy/README.md`。*
