# 麟鲤工作台 CoPaw 协议 Skill（手动挂载）

本目录为**规范模板**。麟鲤后端运行时**不会**在调度过程中自动写入 CoPaw 工作区；**批量升级**已挂载的 Skill 请用运维脚本（见下）。

## 挂载路径

| 角色 | 源 | 智能体工作区（示例） | 平台技能池（示例） |
| --- | --- | --- | --- |
| 业务 Worker | `linli_workbench_worker/`（整包目录） | `.../skills/linli_workbench_worker/` | `.../skill_pool/linli_workbench_worker/` |
| Manager 规划 | `linli_workbench_manager/SKILL.md` | `.../skills/linli_workbench_manager/SKILL.md` | `.../skill_pool/linli_workbench_manager/SKILL.md` |
| Manager 协议转换 | `linli_workbench_manager_converter/SKILL.md` | `.../skills/linli_workbench_manager_converter/SKILL.md` | `.../skill_pool/linli_workbench_manager_converter/SKILL.md` |
| MinerU 解析 | `mineru_file_parse/`（整包目录） | `.../skills/mineru_file_parse/` | `.../skill_pool/mineru_file_parse/` |

`COPAW_WORKSPACE` 通常为 `/root/.copaw/workspaces/{agentId}`。技能池由 `COPAW_SKILL_POOL_ROOT` 配置（默认 `/root/.copaw/skill_pool`）。

**Worker 单技能**：`linli_workbench_worker` 仅覆盖 manager-converter 链路（自然语言正文 + 工具；流程 `agent_result` 由 Manager converter 产出）。Manager 工作区建议同时挂载规划 Skill 与 converter Skill。

## 首次挂载（手动）

```bash
AGENT_ID=default
WS=/root/.copaw/workspaces/$AGENT_ID
cp -R linli_workbench_worker "$WS/skills/"
cd "$WS/skills/linli_workbench_worker" && pip install -r requirements.txt
```

Manager 智能体（如 `Zoq5kh`）：

```bash
mkdir -p "$WS/skills/linli_workbench_manager" "$WS/skills/linli_workbench_manager_converter"
cp linli_workbench_manager/SKILL.md "$WS/skills/linli_workbench_manager/SKILL.md"
cp linli_workbench_manager_converter/SKILL.md "$WS/skills/linli_workbench_manager_converter/SKILL.md"
```

## 批量升级（已挂载 Skill）

在 **CoPaw 宿主机**、与 `/root/.copaw` 同文件系统上执行（需配置 `QWENPAW_BASE_URL`）：

```bash
cd backend
uv run python ../deploy/scripts/sync_copaw_linli_skills.py --env prod --role all --dry-run
uv run python ../deploy/scripts/sync_copaw_linli_skills.py --env prod --role all
```

`--role all` 会更新技能池中 Manager 协议模板（缺失项会自动创建），并刷新各工作区**已存在**的挂载点。`--role worker` 会同步 **`linli_workbench_worker` 整包目录**（源：`copaw/skills/linli_workbench_worker/`）。同一脚本还会同步 **`mineru_file_parse` 整包目录**（源：`copaw/skills/mineru_file_parse/`）。

常用参数：`--role worker|manager|manager_converter|all`、`--agent-id ID`（可重复）、`--force`、`--skip-skill-pool`、`--include-managers`、`--include-builtin`。

环境变量：`COPAW_WORKSPACE_ROOT`、`COPAW_SKILL_POOL_ROOT`、`LINLI_COMMON_SKILLS_DIR`（默认 `copaw/skills`）。

## 与后端的关系

- **节点消息**：统一 `技能：linli_workbench_worker`；正文自然语言；【业务数据】为表结构摘要；读写业务库须执行 `scripts/bizdb.py`（见 **【业务数据库 · 脚本参数】**）；`browser_use` 截图见技能 §4.2。
- **流程推进**：Manager `linli_workbench_manager_converter` 将 Worker 正文转为 **唯一** fenced `agent_result` v2；确认规划后启动的 run 恒 `converterPipeline=true`（双消息：Worker 卡 + Converter 卡）。历史无 converter 的 run 仅只读归档。

### Worker 与 Manager converter 分工（运维参考）

| 项目 | 说明 |
| --- | --- |
| Worker 最终回复 | 自然语言 / Markdown，无协议块 |
| 业务写库 | `bizdb.py write`（技能 §4.3） |
| 文件 | `send_file_to_user`（技能 §4.4） |
| 跨 Worker 交接 | Manager 规划在异 `agent_id` 边的上下游 `description` 写清交付文件契约；Worker 从【节点交付物】读盘（Manager §6.1、Worker §4.1） |
| 节点 description | 纯业务语言；勿写 `handoff`/`routing` 协议术语（分叉条件写在 `edges.condition`，由 Converter 推断 routing） |
| Worker 正文 | 禁止复述 routing/路由建议；人审节点只出业务报告，不写「确认后推进」 |
| 上游节点摘要 | Worker prompt【上游节点结果】仅 `status`/`summary`/`handoffNotes`，不含 routing |
| 流程 routing | 由 `linli_workbench_manager_converter` 推断（忽略 Worker 正文中的协议泄漏） |

**Converter 完成度（Skill 为唯一行为契约）**：先对照 `workerRawText` 与 `nodeDescription` 判完成度；未完成（含正文待决选项）→ `NEED_HUMAN` + `open`/`business`，禁 `flow_gate` 与 `OK+pass`；`nodeRequiresHumanReview` 时 Converter 禁自产 `flow_gate`（人审由后端注入）；任务已完成且无待决问题时方可 `OK`+routing。`business` 选项仅 `resolutionIntent=select`。用户 resolve 后 **仅**显式 `questionKind=flow_gate` 的 `confirm` 走 converter-only；业务确认须重跑 Worker。

- **前端**：每节点两条中栏消息（Worker 原文+工具 / Converter Manager 卡摘要+`HumanActionPanel`）；`questions` 须符合 `questionKind`（`flow_gate` / `business` / `open`）与 `choices` 约定，见 `linli_workbench_manager_converter.md`。
- **无需**修改各智能体 PROFILE / SOUL；契约以本目录模板 + 后端 prompt 为准。

## 离线回放（converter 验收）

在 `backend/` 目录执行（默认 mock，不调用 QwenPaw）：

```bash
uv run python tests/scripts/eval_converter_replay.py
uv run python tests/scripts/eval_converter_replay.py --out reports/converter_replay.md
uv run pytest tests/test_converter_replay_mock.py -q
```

用例见 `backend/tests/fixtures/converter_replay_cases.json`；真机评测预留 `LINLI_EVAL_CONVERTER_LIVE=1`（Phase 5）。

实施进度：Phase 0–4 测试与观测已落地；Phase 5 为 CoPaw 发布与线上观察。
