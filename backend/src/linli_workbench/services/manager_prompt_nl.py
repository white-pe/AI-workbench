from __future__ import annotations

from typing import Any

from linli_workbench.domain.workflow_spec import AgentSessionRecord
from linli_workbench.services.prompt_format_common import (
    format_compact_json_block,
    format_files_minimal,
    format_manager_business_data,
    format_state,
    format_user_messages,
    indent_block,
    section,
)
from linli_workbench.services.protocol_prompt import (
    MANAGER_SKILL_NAME,
    apply_manager_context_mode,
    update_session_context_digest,
)

MANAGER_PROMPT_HEADER = "【麟鲤工作台 · 规划任务】"
MANAGER_SKILL_LINE = f"技能：{MANAGER_SKILL_NAME}"
MANAGER_SKILL_FORMAT_LINE = "输出格式严格按照技能内规定。"


def _format_session_users(users: list[dict]) -> str:
    if not users:
        return "（无）"
    lines: list[str] = []
    for index, user in enumerate(users, start=1):
        user_id = user.get("id") or ""
        name = user.get("name") or "未知"
        description = user.get("description") or ""
        detail = f"id={user_id}"
        if description:
            detail = f"{detail}，说明={description}"
        lines.append(f"{index}. {name}（{detail}）")
    return "\n".join(lines)


def _format_candidate_agents(agents: list[dict]) -> str:
    if not agents:
        return "（无）"
    lines: list[str] = []
    for index, agent in enumerate(agents, start=1):
        name = agent.get("name") or agent.get("id") or "未知"
        details: list[str] = []
        agent_id = agent.get("id") or ""
        if agent_id:
            details.append(f"id={agent_id}")
        role = agent.get("role") or ""
        if role:
            details.append(f"角色={role}")
        description = agent.get("description") or agent.get("tag") or ""
        if description:
            details.append(f"说明={description}")
        if details:
            lines.append(f"{index}. {name}（{'，'.join(details)}）")
        else:
            lines.append(f"{index}. {name}")
    return "\n".join(lines)


def _format_manager_memories(memories: list[dict]) -> str:
    if not memories:
        return "（无）"
    lines = [
        "以下经验来自用户已验收会话。遇到相似任务时，优先复用编排步骤、worker 分配思路、节点依赖和复核点。",
        "只能使用本轮【可编排的数字员工】中的 id；历史 worker 不在候选池时，选择能力最接近的候选员工。",
        "不要复用历史事件的具体执行结果。",
    ]
    for index, memory in enumerate(memories, start=1):
        task = memory.get("task") or ""
        summary = memory.get("summary") or ""
        hint = memory.get("usageHint") or ""
        success_count = memory.get("successCount") or 0
        reuse_count = memory.get("reuseAcceptedCount") or 0
        similarity = memory.get("similarity")
        quality_score = memory.get("qualityScore")
        header = f"{index}. 命中编排经验（验收成功 {success_count} 次，复用后验收 {reuse_count} 次"
        if similarity is not None:
            header += f"，相似度 {similarity}"
        if quality_score is not None:
            header += f"，质量 {quality_score}"
        header += "）"
        lines.append(header)
        if task:
            lines.append(f"   历史任务：{task}")
        if summary:
            lines.append(f"   编排骨架：{summary}")
        if hint:
            lines.append(f"   复用约束：{hint}")
    return "\n".join(lines)


def format_manager_full_context(context: dict[str, Any]) -> list[str]:
    sections: list[str] = []
    task = context.get("taskText")
    if task:
        sections.append(section("【用户任务】", str(task)))
    messages = context.get("userMessages")
    if messages:
        sections.append(section("【对话记录】", format_user_messages(messages)))
    session_users = context.get("sessionUsers")
    if session_users:
        sections.append(section("【任务会话参与者】", _format_session_users(session_users)))
    agents = context.get("candidateAgents")
    if agents is not None:
        sections.append(section("【可编排的数字员工】", _format_candidate_agents(agents)))
    business_data = context.get("businessData")
    if isinstance(business_data, dict) and business_data:
        body = format_manager_business_data(business_data)
        if body:
            sections.append(section("【业务数据库】", body))
    files = context.get("files")
    if isinstance(files, list) and files:
        uploads = [item for item in files if item.get("source") in (None, "upload")]
        if uploads:
            sections.append(section("【用户附件】", format_files_minimal(uploads)))
    state = context.get("state")
    if state:
        sections.append(section("【事件状态】", format_state(state)))
    draft = context.get("draftWorkflowSpec")
    if draft:
        sections.append(
            section("【当前草稿 WorkflowSpec】", format_compact_json_block(draft))
        )
    memories = context.get("managerMemories")
    if isinstance(memories, list) and memories:
        sections.append(section("【历史编排经验】", _format_manager_memories(memories)))
    return [block for block in sections if block]


def format_manager_delta_context(context: dict[str, Any]) -> str:
    nested = context.get("delta")
    delta = nested if isinstance(nested, dict) else context
    bullets: list[str] = []
    state = delta.get("state")
    if state:
        bullets.append(f"- 事件状态：\n{indent_block(format_state(state))}")
    messages = delta.get("userMessages")
    if messages:
        bullets.append(f"- 对话记录：\n{indent_block(format_user_messages(messages))}")
    draft = delta.get("draftWorkflowSpec")
    if draft:
        bullets.append("- 当前草稿已更新（见下）")
    memories = delta.get("managerMemories")
    if isinstance(memories, list) and memories:
        bullets.append(f"- 历史编排经验：\n{indent_block(_format_manager_memories(memories))}")
    body = "\n".join(bullets)
    parts = [section("【本轮变更】", body)]
    if draft:
        parts.append(section("【当前草稿 WorkflowSpec】", format_compact_json_block(draft)))
    return "\n\n".join(part for part in parts if part)


def assemble_manager_prompt_nl(
    *,
    full_context: dict[str, Any],
    session: AgentSessionRecord | None,
    stable_digest: str,
    allow_delta: bool,
) -> str:
    mode, context = apply_manager_context_mode(
        full_context,
        session=session,
        stable_digest=stable_digest,
        allow_delta=allow_delta,
    )
    parts: list[str] = [
        MANAGER_PROMPT_HEADER,
        MANAGER_SKILL_LINE,
        MANAGER_SKILL_FORMAT_LINE,
        "",
    ]
    if mode == "delta":
        delta_body = format_manager_delta_context(context)
        if delta_body:
            parts.append(delta_body)
    else:
        for block in format_manager_full_context(context):
            parts.append(block)
            parts.append("")
    text = "\n".join(parts).strip()
    return f"{text}\n" if text else ""


def prepare_manager_prompt_nl(
    *,
    full_context: dict[str, Any],
    session: AgentSessionRecord | None,
    stable_digest: str,
    allow_delta: bool,
) -> str:
    prompt = assemble_manager_prompt_nl(
        full_context=full_context,
        session=session,
        stable_digest=stable_digest,
        allow_delta=allow_delta,
    )
    if session is not None:
        update_session_context_digest(session, stable_digest=stable_digest, node_id=None)
    return prompt
