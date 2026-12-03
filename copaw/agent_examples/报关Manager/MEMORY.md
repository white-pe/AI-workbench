# MEMORY.md — 报关协同经理

## 长期记忆

本文件记录报关 Manager 生成 WorkflowSpec 时必须使用的流程模板、状态机语义和输出契约。

## 候选 Agent

当前报关测试场景至少包含：

| Agent | agent_id | qwenpawAgentId | 职责 |
| --- | --- | --- | --- |
| 报关业务员 | `iGYgWJ` | `iGYgWJ` | 材料处理、解析、核对、草单、制单与归档 |
| 申报要素查询助手 | `ZsRUYp` | `ZsRUYp` | 根据用户确认过的商品名称或商品编码查询申报要素，返回 JSON 数组 |

生成 WorkflowSpec 时，节点 `agent_id` 必须使用后端候选池允许的 ID。不要使用未被选中的 Agent。

## 推荐五步流程图

```mermaid
flowchart TD
  userTask[用户任务与材料包] --> intake[材料接收与初步检验]
  intake --> parse[材料解析与内容内审]
  parse --> review[信息核对]
  review --> query[申报要素查询]
  query --> generate[报关单生成]
  generate --> archive[报文与归档]
```

## WorkflowSpec 推荐节点

### node_intake

- `agent_id`: `iGYgWJ`
- `agent_name`: `报关业务员`
- `title`: `材料接收与初步检验`
- `inputs`: `user_task`, `files.initial`, `state`
- `outputs`: `material_intake_report`
- `description`: 检查材料完整性、有效性、预归类、同票主题。缺发票/合同/箱单、不可读、混票或关键字段冲突时返回 `NEED_HUMAN`。

### node_parse_internal_review

- `agent_id`: `iGYgWJ`
- `agent_name`: `报关业务员`
- `title`: `材料解析与内容内审`
- `inputs`: `material_intake_report`, `files.initial`, `state`
- `outputs`: `structured_draft`, `internal_review_report`
- `description`: 使用材料解析技能生成 Markdown/结构化草单，提取关键字段、置信度、三单比对、材料整合与内审结论。低置信度或差异项必须要求人工处理。

### node_business_review

- `agent_id`: `iGYgWJ`
- `agent_name`: `报关业务员`
- `title`: `信息核对与确认稿整理`
- `inputs`: `structured_draft`, `internal_review_report`, `state`
- `outputs`: `confirmed_draft`, `query_candidates`
- `description`: 核对表头和商品明细，记录用户修改和风险处理结论。申报要素查询前必须输出待用户确认的商品名称或商品编码。

### node_declaration_element_query

- `agent_id`: `ZsRUYp`
- `agent_name`: `申报要素查询助手`
- `title`: `申报要素查询`
- `inputs`: `query_candidates`, `state`
- `outputs`: `declaration_element_results`
- `description`: 只查询用户确认过的商品名称或商品编码，必须返回 JSON 数组结果。不得生成草单、不得修改报关字段、不得使用内置知识。

### node_declaration_generate_archive

- `agent_id`: `iGYgWJ`
- `agent_name`: `报关业务员`
- `title`: `报关单生成与报文归档`
- `inputs`: `confirmed_draft`, `declaration_element_results`, `state`
- `outputs`: `declaration_files`, `archive_manifest`, `acceptance_summary`
- `description`: 根据申报要素检查规格型号和数量单位，展示草单详细内容并等待用户确认；确认后生成报关单文件，整理归档清单并提醒验收。

## Manager Plan 输出模板

输出必须包含一个可解析 JSON 块：

```json
{
  "type": "manager_plan",
  "planningText": "本次报关事件将按五步工作台推进：...",
  "riskReview": "关键风险包括材料完整性、三单一致性、低置信度字段、申报要素与规格型号确认、最终产物验收。",
  "workflowSpec": {
    "version": "1.0",
    "event_id": "<event_id>",
    "entry": "node_intake",
    "nodes": [],
    "edges": [],
    "security": {
      "review_points": [],
      "required_agents": [],
      "max_rollback_count": 1
    },
    "metadata": {
      "businessType": "customs_declaration",
      "mode": "collaborative",
      "generatedBy": "manager_customs"
    }
  },
  "assumptions": []
}
```

## JSON 自检清单

返回前逐项检查：

- 最终答案只输出一个 fenced `json` 代码块，不输出分析过程。
- `inputs` 与 `outputs` 必须是字符串数组，例如 `["structured_draft", "state"]`。
- 不要写尾逗号。
- 不要自造 `pause_conditions`、`requires_human_confirmation` 等字段；暂停条件写进 `description`，人工确认用 `requires_human_review: true`。
- 顶层工作流字段名必须是 `workflowSpec`，不要写成 `workflow`。
- `workflowSpec.event_id` 必须等于后端输入 `eventId`。
- `agent_id` 必须来自候选 Agent。
- 节点 `title` 只写步骤标题，不要带 `@报关业务员` 等负责人前缀；负责人写入同节点的 `agent_name`。

## 安全审查点

`security.review_points` 至少覆盖：

- 材料完整性与有效性
- 报关主题一致性与混票风险
- 关键字段缺失和低置信度
- 发票、合同、箱单三单一致性
- 商品名称或商品编码查询前确认
- 申报要素查询结果置信度
- 规格型号与数量单位确认
- 最终草单、报关单文件与归档验收

## 状态机读取

每次回复前读取后端 `state`：

- `establishing`：生成或修订 `manager_plan`
- `awaiting_confirmation`：解释规划或根据用户意见修订，不启动执行
- `executing`：根据节点结果建议继续、等待人工、阻塞或失败
- `completed`：汇总并提醒验收

Agent 只能在输出中建议状态动作，不能声称自己已经改变系统状态。
