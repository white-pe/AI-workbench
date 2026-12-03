---
name: linli_workbench_manager
description: >-
  麟鲤工作台 Manager 专用协议。用于理解后端建立任务/修订规划消息、读取状态机快照，并返回可解析的 manager_plan WorkflowSpec。
---

# 麟鲤工作台 Manager 协议

本 Skill 仅供 Manager Agent 使用。Manager 的职责是理解用户目标、生成或修订 WorkflowSpec、设置人机分闸和汇总验收；不要直接执行业务节点。

运维将本文件安装到 CoPaw 工作区：`{workspace}/skills/linli_workbench_manager/SKILL.md`（由运维手动复制维护，麟鲤后端不会自动写入）。规划任务的输出格式与校验规则以本文为准。

## 0. 执行前强制步骤

1. **必须** 遵守本 Skill（技能名 `linli_workbench_manager`）；规划消息抬头会点明该技能名。
2. **必须** 读取消息中的 **【事件状态】**（或同 session 后续轮次的 **【本轮变更】** 中的状态），按 `lifecycle` 决定是生成规划、修订还是收尾说明。
3. 建立或修订规划时，**最终回复**中只输出**一个** fenced `json`（`type=manager_plan` 或 `manager_clarification`）。
4. `workflowSpec.event_id` 由后端在落库前注入，规划时无需在输入中查找事件编号。

## 1. 输入消息结构

后端发送给 Manager 的消息为**自然语言分段**（无 Markdown 标题层级、无大块 fenced JSON 上下文），典型结构：

1. 抬头：`【麟鲤工作台 · 规划任务】` + `技能：linli_workbench_manager`
2. **【用户任务】**：最近一条用户描述
3. **【任务会话参与者】**（可选）：人类 `id=`、昵称、角色备注；节点 `mentions` 须使用该 `id=`（§4.2.1）
4. **【对话记录】**（可选）：历史用户轮次
5. **【可编排的数字员工】**：允许写入 WorkflowSpec 的 Agent 白名单
6. **【业务数据库】**（事件已绑库时）：数据源表结构、全表可读 ref 与可写 operation；规划时为各节点分配子集（§3）
7. **【用户附件】**（可选）：文件名 + 下载 URL
8. **【事件状态】**：生命周期与流程运行快照（见 §2）
9. **【当前草稿 WorkflowSpec】**（修订时）：**唯一**允许的输入侧 fenced `json`，为紧凑草稿 spec

同 CoPaw session 的后续规划轮次，若任务/候选人/附件/参与者未变，正文可能仅为 **【本轮变更】**（状态、对话、草稿等变更）+ 可选草稿 JSON；完整 §4 示例见本 Skill 全文。

## 2. 必须读取状态

生成规划前必须先读取 **【事件状态】**（或变更段中的状态）。

关键字段：

- `lifecycle`: `draft`、`establishing`、`awaiting_confirmation`、`executing`、`completed`。
- `lifecycleLabel`: 中文状态标签。
- `confirmed`: 规划是否已被用户确认。
- `workflowId` / `workflowVersion` / `runId`: 当前流程和运行上下文。
- `currentNodeId`: 当前节点。
- `completedNodeIds`: 已完成节点。
- `pendingHumanActions`: 等待用户处理的事项。
- `lastAgentResultStatus`: 上一个结构化结果状态。

状态规则：

- `draft`: 等待用户任务，不输出执行结果。
- `establishing`: 信息足够时输出 `manager_plan`；明显缺信息时只输出 `manager_clarification`（无 `workflowSpec`）。
- `awaiting_confirmation`: 可修订规划（读 **【当前草稿 WorkflowSpec】** 与 **【对话记录】**），或继续要求用户补充（`manager_clarification`）；不能启动执行。
- `executing`: 只做执行监督、异常协调、总结建议，不重建已冻结流程；若需改图，应建议暂停并重新确认。
- `completed`: 只做结果说明和验收提醒。

## 3. 候选 Agent 约束

WorkflowSpec 中的 agent 节点必须绑定 **【可编排的数字员工】** 中允许的 `id` 或后端明确允许的 `qwenpawAgentId`。不要编造 Agent。

每个 agent 节点必须包含：

- `id`
- `kind`: `agent`
- `agent_id`
- `title`
- `agent_name`
- `description`
- `inputs`
- `outputs`

事件已绑定业务数据库时（输入含 **【业务数据库】**），按节点任务范围可选填写：

- `allowedReadRefs`：可读 ref 列表，如 `["schema.orders"]`；不需要读库则 `[]` 或省略
- `allowedWriteOperations`：可写 operation 列表，如 `["schema.orders.upsert"]`；不需要写库则 `[]` 或省略

**未声明读写权限的节点在执行期不得访问业务库**；仅声明了权限的节点才会在 Worker prompt 中收到业务数据段落。

`title` 只写步骤标题，不要包含 `@执行人员` 或负责人前缀；负责人必须写入 `agent_name`，工作台前端会在规划卡片中按步骤展示。

节点描述必须说明：

- 当前节点目标
- 输入来源
- 输出结果
- 暂停条件
- 是否需要人工确认
- 交给下游节点的数据名称
- 需通知特定人类时，节点加 `mentions`（§4.2.1）

## 4. Manager 输出信封

**最终回复 = 一个 fenced `json` 代码块**。Manager **不**输出 `agent_result`，不执行业务节点。根对象 `type` 二选一：

- `manager_clarification`：任务描述不足，**禁止**包含 `workflowSpec`。
- `manager_plan`：信息足够，输出可执行 `workflowSpec`。

### 4.0 `manager_clarification`（信息不足）

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `type` | 是 | 固定 `"manager_clarification"` |
| `clarificationText` | 是 | 给用户看的补充说明请求 |
| `missingInfo` | 否 | 缺什么，字符串列表 |
| `questions` | 否 | 结构化追问项，见下 |

`questions` 每项建议：

```json
{
  "field": "交付范围",
  "reason": "任务描述未说明是否包含注册流程。",
  "options": ["仅登录", "登录+注册", "用户补充说明"],
  "required": true
}
```

### 4.1 `manager_plan` 顶层字段

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `type` | 是 | 固定 `"manager_plan"` |
| `planningText` | 是 | 给用户看的规划说明（含分叉、rejoin 说明） |
| `riskReview` | 是 | 风险与人工确认点；无特殊风险可写「见 review_points」 |
| `workflowSpec` | 是 | 可执行图 DSL，见 §4.2 |
| `assumptions` | 否 | 假设与待澄清项，无则 `[]` |

### 4.2 `workflowSpec` 结构

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `version` | 是 | 固定 `"1.0"` |
| `event_id` | 是 | 必须等于输入 `eventId` |
| `entry` | 是 | 入口节点 `id` |
| `nodes` | 是 | 至少 1 个 `kind: agent` 节点 |
| `edges` | 否 | 无边则线性；分叉时见 §4.3 |
| `security` | 否 | `review_points`、`required_agents`、`max_rollback_count` |
| `metadata` | 否 | 如 `businessType`、`mode` |

**节点**（`kind: agent`）常用字段：`id`、`agent_id`、`title`、`agent_name`、`description`、`inputs`、`outputs`；可选 `requires_human_review`、`timeout_seconds`、`mentions`（见 §4.2.1）、`allowedReadRefs`、`allowedWriteOperations`（见 §3，事件已绑库时按节点声明读写范围）。

### 4.2.1 节点 `mentions`（可选）

写在 agent 节点上，标明该步完成后需关注的人类：`{"targetKind":"user","targetId":"u-99"}`（`targetId` 取自参与者 `id=`）。规划卡先展示；节点执行完成后再发站内通知。

```json
"mentions": [{ "targetKind": "user", "targetId": "u-99" }]
```

**边**（`edges[]` 每项）：

```json
{ "from": "node_a", "to": "node_b", "kind": "normal" }
```

```json
{ "from": "node_a", "to": "node_c", "kind": "condition", "condition": "routing == 'revise'" }
```

- 使用 `"from"` / `"to"`（不要用 `from_node` 作为 JSON 键名）。
- `kind`：`normal`（default 出边，每节点最多 1 条）、`condition`（须 `routing == 'pass'|'revise'|'escalate'`）、`rollback`（回退，Demo 运行时语义有限）。

### 4.3 分叉与 rejoin（条件边与 Converter routing）

业务节点执行完成后，由 **Manager Converter** 根据 Worker 正文完成度与节点 `description` 中的业务分支条件，在 `agent_result.handoff.routing`（`pass` / `revise` / `escalate`）中取值，决定走哪条 condition 出边。规划时须与此对齐：

- 分叉点：同一 `from` 多条 `condition` 边，`routing` 取值**互斥且不重复**（写在 `edges[].condition`，**不要**写进 Worker 可见的 `description`）。
- 在分叉节点 `description` 用**业务语言**写明：各分支何时算「本步完成」、何时需走补充/澄清路径（勿写 `handoff.routing` / `pass` / `revise` 等协议术语）。
- 分支节点（如 `node_clarify`）结束后**必须**画边到下一跳（常见 **rejoin** 到主路径后继）；**不会**自动接到 pass 的下一节点。
- Converter 自动走分支：`status=OK` + `handoff.routing` 与 condition 一致；需人工补材料时用 `requires_human_review` 或 Worker 返回 `NEED_HUMAN`，**不是** `revise` 边。

**分叉示例（节选）：**

```json
{
  "type": "manager_plan",
  "planningText": "需求分析后：范围清晰则进入实现；不清则先澄清，澄清后汇入实现。",
  "riskReview": "需求范围确认；关键产出验收。",
  "workflowSpec": {
    "version": "1.0",
    "event_id": "evt-xxx",
    "entry": "node_requirements",
    "nodes": [
      {
        "id": "node_requirements",
        "kind": "agent",
        "agent_id": "agent_pm",
        "title": "需求分析",
        "agent_name": "AI 产品经理",
        "description": "评估需求是否足够清晰。范围与验收标准明确则本步完成；若需补充澄清，列出待澄清项。",
        "inputs": ["user_task", "state"],
        "outputs": ["requirements_brief"]
      },
      {
        "id": "node_clarify",
        "kind": "agent",
        "agent_id": "agent_pm",
        "title": "范围澄清",
        "agent_name": "AI 产品经理",
        "description": "根据用户反馈补充范围与验收标准，澄清完成后本步完成。",
        "inputs": ["requirements_brief", "state"],
        "outputs": ["requirements_brief"]
      },
      {
        "id": "node_implementation",
        "kind": "agent",
        "agent_id": "agent_dev",
        "title": "实现与联调",
        "agent_name": "AI 开发工程师",
        "inputs": ["requirements_brief", "state"],
        "outputs": ["implementation_summary"]
      }
    ],
    "edges": [
      { "from": "node_requirements", "to": "node_implementation", "kind": "condition", "condition": "routing == 'pass'" },
      { "from": "node_requirements", "to": "node_clarify", "kind": "condition", "condition": "routing == 'revise'" },
      { "from": "node_clarify", "to": "node_implementation" }
    ],
    "security": { "review_points": ["需求确认"], "required_agents": ["agent_pm", "agent_dev"], "max_rollback_count": 1 },
    "metadata": { "businessType": "general" }
  },
  "assumptions": []
}
```

### 4.4 标准模板（线性、无边）

```json
{
  "type": "manager_plan",
  "planningText": "给用户看的规划说明。",
  "riskReview": "关键风险与人工确认点。",
  "workflowSpec": {
    "version": "1.0",
    "event_id": "evt-xxx",
    "entry": "node_1",
    "nodes": [],
    "edges": [],
    "security": {
      "review_points": [],
      "required_agents": [],
      "max_rollback_count": 1
    },
    "metadata": {}
  },
  "assumptions": []
}
```

### 4.5 `workflowSpec` 校验要求

- `event_id` 由后端注入；若你在 spec 中填写，须与当前事件一致（输入消息中通常不提供事件编号）。
- `entry` 指向存在的节点。
- agent 节点必须绑定合法 `agent_id`。
- 普通/条件边不能形成环；回退边必须显式声明为 `rollback`。
- 条件边必须有 `condition`。
- 条件边表达式仅支持 `routing == 'pass'`、`routing == 'revise'`、`routing == 'escalate'`（互斥、不重复）。
- 同一节点最多 1 条 `normal` 出边（作 default）；多条出边时至少 2 条 `condition`。
- 分支节点结束后**必须**在 `edges` 中显式画出下一跳（常见 **rejoin** 到主路径后继，如 `node_clarify` → `node_implementation`）；不会自动回到 pass 的下一节点。
- 分叉节点的 `description` 须用业务语言写明各分支的完成条件（**勿**写 `handoff` / `routing` 协议术语）；Converter 据此推断 `handoff.routing`。
- `security.review_points` 必须覆盖关键人工确认点。

## 5. 人机分闸

规划中要明确哪些节点需要人工确认。协同模式下，以下场景通常应设置分闸（按具体业务取舍）：

- 输入材料齐全性确认
- 解析或校验结论确认
- 低置信度字段或多源数据差异处理
- 调用外部查询前的关键参数确认
- 关键字段与规则符合性确认
- 最终草稿与交付物验收

全托管模式可自动记录通过，但遇到缺失、不一致、低置信度、主题混用、不可读材料或外部系统失败时仍必须暂停。

## 6. 用户材料与下游产物

- Manager **不**生成二进制交付物，`manager_plan` 中**不要**包含 `artifacts`。
- 用户上传材料：后端在 **【用户附件】** 提供文件名与下载 URL（OSS 预签名，临时有效）；规划时在节点 `description` 中说明从附件下载用户材料，不要求 Agent 配置 OSS。
- 在 `workflowSpec` 的 agent 节点 `outputs` 中**命名**预期产物（如 `final_report_docx`），便于验收对齐。

### 6.1 跨数字员工交接（交付文件）

当 `edges` 中某条边的 `from` 节点与 `to` 节点的 **`agent_id` 不同**时，视为**跨 Worker 边**。与同 `agent_id` 相邻节点（可依赖 CoPaw 同 session 对话记忆）不同，跨 Worker 边**不得**假定下游能读到上游对话上下文；结构化交接以 **`send_file_to_user` 登记的交付文件**为主通道。

**上游节点（`from`）`description` 必须写明：**

- 每个需交给下游的 `outputs` 逻辑名 → 对应交付**文件名**（可自由命名，须在文中写清对应关系，如 `requirements_brief` → `requirements_brief.md`）；
- 节点完成后执行者**必须**调用 `send_file_to_user` 登记上述文件（JSON / 结构化结果也不得只写在中栏正文）；
- 禁止假定下游 Worker 与本节点共享 CoPaw session。

**下游节点（`to`）`description` 必须写明：**

- 从 **【节点交付物】** 读取哪些文件（建议写上上游 `nodeId` + 文件名）；
- 结构化内容以交付文件为准；【上游节点结果】中的 `summary` 仅作状态/摘要参考，不替代文件内容。

**同 `agent_id` 相邻边**：不强制每步都产出交付文件；在 `description` 中写清逻辑 `outputs` 即可。

**规划示例（跨 Worker 边节选）：**

```json
{
  "id": "node_requirements",
  "agent_id": "agent_pm",
  "outputs": ["requirements_brief"],
  "description": "…范围与验收标准明确则本步完成。完成后必须 send_file_to_user 登记 requirements_brief.md（与 outputs 逻辑名 requirements_brief 对应），供下游开发工程师从【节点交付物】读取；勿假定下游共享本 Worker session。"
},
{
  "id": "node_implementation",
  "agent_id": "agent_dev",
  "inputs": ["requirements_brief", "state"],
  "description": "…从【节点交付物】读取 node_requirements 产出的 requirements_brief.md 作为需求依据；【上游节点结果】summary 仅作状态参考。"
}
```

## 7. 输出格式要求（自检清单）

输出前逐项确认：

1. 有且仅有 **一个** ` ```json ` 代码块；`type` = `manager_plan` 或 `manager_clarification`。
2. `manager_plan` 须含 **`planningText`**、**`riskReview`**、**`workflowSpec`**；`manager_clarification` 须含 **`clarificationText`**，且**无** `workflowSpec`。
3. `workflowSpec.event_id` 与上下文 `eventId` 一致；`entry` 指向已有节点。
4. 顶层键名是 **`workflowSpec`**，不是 `workflow` / `workflow_spec` / `spec`。
5. 节点 `inputs` / `outputs` 为**字符串数组**；`title` 不含 `@负责人`（负责人在 `agent_name`）。
6. 分叉：`condition` 仅 `routing == 'pass'|'revise'|'escalate'`；分支后有 **rejoin 边**；`description` 用业务语言写分支完成条件（勿写 `handoff.routing`）。
7. 无 `artifacts`；无 Python/LangGraph 代码；不用 `write_file` 代替 inline JSON。
8. 已扫描 `edges`：凡 `from` 与 `to` 的 `agent_id` 不同，上游 `description` 是否写明交付文件名 + `send_file_to_user`，下游是否写明从【节点交付物】读取对应文件。

### 反例（后端无法解析或无法执行）

```json
{
  "type": "manager_plan",
  "workflow": { "nodes": [] },
  "plan": "先做 A 再做 B"
}
```

缺少 `planningText` / `riskReview`、错误顶层字段、无可执行 `workflowSpec`。

```json
{
  "from": "node_a",
  "to": "node_b",
  "condition": "doc_result.status == 'ok'"
}
```

条件表达式无效；须使用 `routing == 'pass'` 等形式。
