# AGENTS.md — 后端（FastAPI + LangGraph）

处理 `backend/` 内文件时与根目录 `AGENTS.md` 合并生效。产品语义、编排方案与 API 契约细节见根目录 `产品说明文档.md`；跨端名词见根文档 §2–§3。

本迁移目录另支持 `AGENT_BACKEND=agentscope`。该模式走 `integrations/agentscope_runtime.py` 和本地目录，不同步 CoPaw；下文有关远程工作区与 QwenPaw 必配的描述只适用兼容模式。运行和验收见根目录 `AGENTSCOPE_RUNBOOK.md`。

---

## 1. 事实来源与协作原则

| 内容 | 位置 |
| --- | --- |
| 运行时入口与环境 | `src/linli_workbench/main.py`、`.env.development` |
| REST / SSE API | `src/linli_workbench/api/v1/` |
| 请求/响应模型 | `src/linli_workbench/schemas/` |
| 编排与 Agent 调用 | `src/linli_workbench/services/orchestration/`（`orchestration_service.py` 为兼容 re-export） |
| 领域模型与状态机 | `src/linli_workbench/domain/` |
| 持久化与增量写 | `src/linli_workbench/persistence/` |
| Manager/Worker 协议与 Skill | `../copaw/skills/`、`catalog/managers.json` |
| 数据库迁移 | `alembic/`（工作台库，含 Schema 业务表） |
| 测试 | `tests/`（`pytest`；MySQL 集成带 `mysql` marker） |

改 Manager / LangGraph / WorkflowSpec 语义时，**先**更新 `产品说明文档.md` 技术附录，再改编排与 API。

---

## 2. 模块划分

```
backend/src/linli_workbench/
  main.py
  core/request_context.py、aibridge_auth.py、data_bootstrap.py、config.py
  api/v1/                                   # events、files、workflows、dashboard、event-folders、SSE 等
  schemas/                                  # workbench、workflow、dashboard、notification、…
  services/
    orchestration/                            # service.py（Mixin 组合）、planning*.py、workflow_runner、node_runner、agent_runner、human_guidance、…
    orchestration_service.py                  # re-export OrchestrationService + execution_tasks
    workflow_service.py                       # maybe_auto_confirm_planning 等
    converter_context_builder.py              # CONVERTER_CONTEXT_VERSION=2
    manager_converter_service.py、session_keys.py、protocol_retry.py、human_action_resolve.py
    catalog_entitlement_service.py            # 按用户过滤 managers/agents（迁移 014）
    agent_catalog_service.py、agent_catalog_sync_service.py、agent_catalog_sync_scheduler.py
    mention_targets.py、agent_mention_service.py、session_users_prompt.py、members_display.py
    dashboard_scope.py、dashboard_service.py  # 任务总览现场聚合（无 dashboard_record）
    workflow_execution_metrics.py、digital_workers_metrics.py、human_in_loop_metrics.py
    risk_compliance_metrics.py、collaboration_files_metrics.py
    dashboard_agent_health.py、dashboard_display_labels.py
    file_access_service.py                    # 文件 access/preview/download（OSS 302 优先）
    event_service.py、event_folder_service.py、message_service.py、file_service.py、…
    business_data/                            # registry、service、manager_context（user id 解析）、operations/schema_generic.py
      schema/                                 # models、validator、registry（DSL 校验与 operation 展开）
    human_confirmation/                       # 真人确认邮件
    notification/
  domain/                                     # WorkflowSpec、state_machine、execution_state、auto_proceed、message_routing
  persistence/
    memory_store.py、mysql_event_repository.py、event_incremental_writes.py
    workflow_dashboard_record.py、digital_workers_dashboard_record.py、human_in_loop_dashboard_record.py
    risk_compliance_dashboard_record.py、collaboration_files_dashboard_record.py
  integrations/qwenpaw.py、agent_dispatch.py、copaw_files.py
  realtime/                                   # RealtimeHub + connection_manager

backend/catalog/managers.json                 # manager_generic、mo4Fas（报关）、gHFqk8、dBRYiy 等
../copaw/skills/                              # 协议 Skill 模板（sync 脚本源）
../copaw/agent_examples/                       # CoPaw 示例工作区（非运行时）
backend/tests/
backend/alembic/                              # 001–019（…017 schema_json、018 workbench_schema_records、019 agent memories）
deploy/scripts/                 # sync_copaw_linli_skills（见 deploy/README.md）
```

运行时 JSON/本地 staging 默认 `backend/data/`（`LINLI_DATA_DIR` 留空即可）。`AGENT_CATALOG_SYNC_INTERVAL_SECONDS` 默认 300（dev 常配 120）。

---

## 3. 实现进度与边界

| 区域 | 状态 |
| --- | --- |
| 事件与协作者 | CRUD（MySQL 增量写 + 分片读；`auto_proceed_enabled` 迁移 `016`）；`workbench_event_participants`（`011`）；`GET /users`；侧栏文件夹 `event-folders`（`008`） |
| 目录 entitlement | `workbench_user_catalog_entitlements`（`014`）；`CatalogEntitlementService` 过滤 `managers`/`agents` 列表；无记录则不过滤 |
| 自动推进 | `WorkflowService.maybe_auto_confirm_planning`；规划结束后 `OrchestrationService.schedule_workflow`；跳过 `requires_human_review` 与 flow_gate confirm 的 `NEED_HUMAN`（`domain/auto_proceed.py` + `node_runner` + `human_guidance`）；风险阻断、业务题、澄清仍暂停 |
| 消息路由与 @ | `domain/message_routing.py`（`human_only` / `schedule_planning` / `direct_agent` 预留）；`mention_targets.py`、`agent_mention_service`；单条至多 1 个 digital @ |
| 编排与 QwenPaw | WorkflowSpec 草稿/校验/预览；LangGraph 执行；须 `QWENPAW_BASE_URL`；`AgentCatalogSyncService` 周期同步 `data/agents.json`；`POST /api/v1/agents/sync`；启动时 `WorkflowRecoveryService` 扫描 `pending/running` run，`pending` 重新调度，`running` 因当前仅内存 checkpoint 而标记失败并写审计 |
| Manager 规划 | `catalog/managers.json`；CoPaw 输出 `manager_plan` 再校验落库；Skill `linli_workbench_manager`；报关模板 `copaw/agent_examples/报关Manager/` |
| Manager 协议转换 | `converterPipeline=true`：Worker（`linli_workbench_worker` 整包 + `bizdb.py`，无协议 JSON）→ `manager_converter`（**仅** fenced `agent_result`）→ v2；业务读写 `POST /api/v1/events/reads|writes`；`node_results.structuredData` 恒 `{}`；session：Worker `linli:{eventId}:{agentId}`、Converter `linli:{eventId}:{nodeId}:manager:converter`、规划 `linli:{eventId}:manager:planning` |
| 智能体经验记忆 | `workbench_agent_memories`（迁移 `019`）+ `services/agent_memory_service.py`；仅 `EventService.accept()` 验收成功后学习，`learnedRole=manager` 记录编排骨架/Worker 分配/节点依赖，`learnedRole=worker` 记录问题拆解与执行步骤；规划前注入 `managerMemories`，节点执行前注入 `agentMemories`；召回按相似度、成功次数、复用后验收次数 `reuseAcceptedCount` 与更新时间综合排序；审计 `manager.memory_matched` / `agent.memory_matched` / `agent.memory_learned`；不得在节点 OK 时提前学习，不得写入历史事件具体结果、名单、数值、文件名或敏感数据 |
| 消息时间线（协议） | 执行节点 Worker + Converter 两条；`protocolPayload.type`：`manager_plan` / `manager_clarification` / `agent_result`；converter 解析失败 → `protocol_parse_failed`；`protocol_retry` 同 session 重试 1 次 |
| 静态条件分支 | WorkflowSpec 条件边 `routing == 'pass'|'revise'`；Worker 填 `handoff.routing` |
| 文件与截图 | staged/commit/preview；`FileAccessService`（OSS 302 优先）；`screenshot-access` 冷启动映射；`browser_screenshot` ingest 但列表/SSE 排除；`copaw_files` 默认 `local_first`（`LINLI_COPAW_FILES_READ_MODE`） |
| SSE 与通知 | `GET .../events/{id}/stream`、`GET .../users/me/notifications/stream`；`workbench_notifications` / `workbench_user_settings`（`012` collab 邮件）；落库后 `append_audit_entry_async`；`workflow_done` → `awaiting_acceptance` |
| 看板 API | `dashboard_scope` + 排除 `guideDraft`；**任务总览** `dashboard_service.get_event_overview_snapshot`（现场算，无 record）；其余 Tab：`workflow_execution_metrics`、`digital_workers_metrics`（+ `dashboard_agent_health`）、`human_in_loop_metrics`（超时默认 24h）、`risk_compliance_metrics`（`overallRiskLevel≠none`）、`collaboration_files_metrics`（消息排除 `summary`、大文件 10 MiB）；对应 `*_dashboard_record` 瘦身读 |
| 身份与安全 | v1 除 `/health` 外须 `X-Linli-User-Id`；aibridge 校验 Sa-Token 后注入用户 id；可选 `LINLI_AIBRIDGE_API_KEY` |
| 可观测性 | `observability/`：结构化日志上下文、内存 metrics、最近告警、trace span；`GET /workbench/observability/snapshot` 暴露 counters/gauges/timings + SSE 连接数；Agent/QwenPaw、Manager Converter、风险审查、协议解析失败、OSS、SMTP、SSE 已埋点 |
| 业务数据库 | `DATABASE_URL`：`workbench_data_sources.schema_json` + `workbench_schema_records`（FK）；`schema.{tableKey}.upsert` / `schema.{tableKey}`；`operations/schema_generic.py`；`GET/POST /api/v1/data-sources`、`GET .../schema`；`POST /api/v1/events/reads`（分页读）、`POST /api/v1/events/writes`；Worker prompt 仅注入 Schema 摘要，行数据经 `copaw/skills/linli_workbench_worker/scripts/bizdb.py` |
| Manager 澄清与预执行 | `manager_clarification`（无 WorkflowSpec）；`draft`/`establishing`/`awaiting_confirmation` 用户消息 → `schedule_planning`（仅 @ 人类 → `human_only`） |
| Agent 文件与访问（服务） | prompt【用户附件】优先 OSS 预签名 URL，否则 Linli `accessUrl`；【节点交付物】仅 `workspaceLocalPath`；ingest `artifactRef=local:{posixPath}` |

---

## 4. 技术与工程约定

- **框架**：Python 3.11+、FastAPI、uv、SQLAlchemy 2 + Alembic、混合文件存储（`HybridFileBlobStore` + `file_cache_sweeper`）。

- **单实例写锁**：Demo 假设**单后端实例**；同一 `event_id` 所有写路径须 `async with store.get_lock(event_id)`。Repository 短事务（`async with session.begin()`），**禁止**锁内嵌套 `run_async` 或长事务。多实例需分布式锁（当前非目标）。

- **读路径**：热路径 `await store.require_async`；勿在新代码热路径用 `MemoryStore.get()`。

- **增量写矩阵**：热路径 `MemoryStore.persist_*_async` → `event_incremental_writes.incremental_flush_async`（默认不同步 audit/pending 批量）。审计与待办分别 `append_audit_entry_async` / `upsert_pending_action(s)_async`。`save_full_async` / `sync_all_children` **仅**迁移脚本。

- **分片读 API**：`GET /events/{id}` → `EventDetailCore`；`/messages`、`/workflow`、`/files` 分片；`?legacy=1` 短期全量兼容。

```bash
cd backend
uv sync
uv run linli-workbench --env dev
uv run pytest -m "not integration"   # 本地快速
uv run pytest -n auto                # 全量（须 DATABASE_URL）
```

**MySQL 迁移**：`LINLI_ENV` 选择 env；`uv run alembic upgrade head`（含 Schema 行表 `018`）。详见根 `README.md`「数据库迁移（Alembic）」。

---

## 5. 后端操作顺序

1. **改 API 契约**：`api/v1/` + `schemas/`；同步 `frontend/src/api/` 与 README 接口速查。改业务库 Schema DSL / 写路径时同步 `services/business_data/schema/`、`operations/schema_generic.py`、前端 `schemaDesigner.ts`、Skill 与产品说明。
2. **改看板口径**：`dashboard_service.py` / `*_metrics.py`、`schemas/dashboard.py`、产品说明 §6.2.6；同步前端 `types/dashboard.ts` 与 `utils/dashboard*.ts`。
3. **改编排 / WorkflowSpec**：先 `产品说明文档.md`，再 `services/orchestration/`、`domain/`；Skill 变更同步 `copaw/skills/`。
4. **改持久化**：`persistence/` + 新 Alembic revision；勿在运行时调用全量 `save_full_async`。
5. **加测试**：`tests/test_schema_validator.py`、`tests/test_schema_operations.py`、`tests/test_business_data.py`、`tests/test_api_*.py`、`tests/test_workflow_*.py`、`tests/test_*_metrics_service.py`、`tests/test_dashboard_overview_service.py`。
6. **改路由或种子事件**：同步 `tests/fixtures/events/`。

`LINLI_DEFAULT_USER_ID` 仅用于遗留数据/迁移脚本；业务逻辑勿写死用户 ID。
