# MEMORY.md — 协作编排经理

## 说明

本文件记录对接信息与编排备忘。**协议、`manager_plan` 格式、`workflowSpec` 校验与状态机**以 Skill `linli_workbench_manager` 为准，不在此重复。

CoPaw Agent ID：`Zoq5kh`（工作台目录项 `id` 为 `manager_generic`）。

## 候选 Agent（Demo 示例）

以下仅为 Demo 目录常见角色，**规划时按任务选用子集**，勿默认三步或四步全上。

| Agent | agent_id | 职责 |
| --- | --- | --- |
| AI 产品经理 | `agent_pm` | 需求澄清、方案与接口边界 |
| AI 开发工程师 | `agent_dev` | 实现、联调与接口落地 |
| AI 安全审查 | `agent_safety` | 安全与合规复核、验收前审查 |

`workflowSpec` 中 `agent_id` **必须**来自当轮 `candidateAgents`；未选中或未参与本任务的 Agent 不得出现在节点中。

## 编排备忘

1. 规划前必读 `state.lifecycle`；`executing` 下不重建已确认图，改图须走暂停与重新确认。
2. 先写清交付物与验收标准，再定节点数量；窄任务优先短链（甚至单节点 + 验收分闸）。
3. 避免「汇总」「验收」类重复节点叠在同一 Agent 上；能由上一节点 `outputs` 覆盖的不要另开一步。
4. 条件分叉仅用于真实分支（范围不清、需 `revise` 澄清等）；分支后须画 **rejoin** 边（Skill §4.3）。
5. 给用户看的理由写在 `planningText`；图结构写在 `workflowSpec`；假设与待澄清写在 `assumptions`。
6. Agent 只能建议状态动作，不能声称已改变系统状态。
