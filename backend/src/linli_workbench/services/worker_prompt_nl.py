from __future__ import annotations
from typing import Any

from linli_workbench.domain.workflow_spec import AgentSessionRecord
from linli_workbench.services.prompt_format_common import (
    format_deliverables_minimal,
    format_files_minimal,
    format_guidance_items,
    format_prior_outputs,
    format_state,
    format_worker_business_schema,
    indent_block,
    section,
)
from linli_workbench.services.protocol_prompt import (
    WORKER_SKILL_NAME,
    apply_worker_context_mode,
    update_session_context_digest,
)

WORKER_PROMPT_HEADER = "【麟鲤工作台 · 节点任务】"
WORKER_DELTA_NOTICE = (
    "本会话中附件与协作模式（若有）已在上文提供；"
    "任务范围仅以【当前节点】说明为准，勿延续上一节点，勿按整单流程从头执行。"
)


def format_event_scope_section(
    *,
    event_id: str,
    node_id: str,
    run_id: str | None = None,
) -> str:
    lines = [
        f"eventId：{event_id}",
        f"nodeId：{node_id}",
    ]
    if run_id:
        lines.append(f"runId：{run_id}")
    lines.append("脚本参数须与以上 ID 一致，勿自行编造。")
    return section("【事件标识】", "\n".join(lines))


def format_current_node(context: dict[str, Any]) -> str:
    lines = [
        f"节点 ID：{context.get('nodeId') or ''}",
        f"标题：{context.get('nodeTitle') or ''}",
        f"说明：{context.get('nodeDescription') or ''}",
    ]
    return "\n".join(lines)


def _format_mode(mode: str) -> str:
    return f"协作模式：{mode}"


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


def _format_agent_memories(memories: list[dict]) -> str:
    if not memories:
        return "（无）"
    lines = [
        "以下为同一数字员工处理相似节点沉淀的经验；可优先复用步骤、字段口径和产物组织方式。"
        "如与当前节点、附件、用户说明或业务数据冲突，以当前上下文为准。"
    ]
    for index, memory in enumerate(memories, start=1):
        task = memory.get("task") or ""
        summary = memory.get("summary") or ""
        hint = memory.get("usageHint") or ""
        success_count = memory.get("successCount") or 0
        reuse_count = memory.get("reuseAcceptedCount") or 0
        similarity = memory.get("similarity")
        quality_score = memory.get("qualityScore")
        header = f"{index}. 命中经验（成功 {success_count} 次，复用后验收 {reuse_count} 次"
        if similarity is not None:
            header += f"，相似度 {similarity}"
        if quality_score is not None:
            header += f"，质量 {quality_score}"
        header += "）"
        lines.append(header)
        if task:
            lines.append(f"   历史任务：{task}")
        if summary:
            lines.append(f"   经验内容：{summary}")
        if hint:
            lines.append(f"   复用建议：{hint}")
    return "\n".join(lines)


def format_worker_full_context(
    context: dict[str, Any],
    *,
    extra_sections: list[str] | None = None,
) -> list[str]:
    sections: list[str] = []
    sections.append(section("【当前节点】", format_current_node(context)))
    session_users = context.get("sessionUsers")
    if session_users:
        sections.append(
            section("【任务会话参与者】", _format_session_users(session_users))
        )
    files = context.get("files")
    if isinstance(files, list) and files:
        uploads = [item for item in files if item.get("source") == "upload"]
        deliverables = [item for item in files if item.get("workspaceLocalPath")]
        if uploads:
            sections.append(section("【用户附件】", format_files_minimal(uploads)))
        if deliverables:
            sections.append(
                section("【节点交付物】", format_deliverables_minimal(deliverables))
            )
    state = context.get("state")
    if state:
        sections.append(section("【事件状态】", format_state(state)))
    prior = context.get("priorOutputs")
    if isinstance(prior, dict) and prior:
        sections.append(section("【上游节点结果】", format_prior_outputs(prior)))
    guidance = context.get("userGuidance")
    if guidance:
        sections.append(section("【用户说明】", format_guidance_items(guidance)))
    queued = context.get("queuedUserGuidance")
    if queued:
        sections.append(section("【排队中的用户说明】", format_guidance_items(queued)))
    mode = context.get("mode")
    if mode:
        sections.append(section("【协作模式】", _format_mode(str(mode))))
    schema = context.get("businessSchema")
    if isinstance(schema, dict) and schema:
        sections.append(section("【业务数据】", format_worker_business_schema(schema)))
    memories = context.get("agentMemories")
    if isinstance(memories, list) and memories:
        sections.append(section("【历史经验】", _format_agent_memories(memories)))
    if extra_sections:
        sections.extend(extra_sections)
    return [block for block in sections if block]


def _format_worker_file_delta_bullets(files: list[dict]) -> list[str]:
    bullets: list[str] = []
    uploads = [item for item in files if item.get("source") == "upload"]
    deliverables = [item for item in files if item.get("workspaceLocalPath")]
    if uploads:
        bullets.append(f"- 用户附件：\n{indent_block(format_files_minimal(uploads))}")
    if deliverables:
        bullets.append(f"- 节点交付物：\n{indent_block(format_deliverables_minimal(deliverables))}")
    return bullets


def format_worker_delta_context(
    delta: dict[str, Any],
    *,
    extra_sections: list[str] | None = None,
) -> str:
    bullets: list[str] = []
    if any(key in delta for key in ("nodeId", "nodeTitle", "nodeDescription")):
        node_slice = {
            "nodeId": delta.get("nodeId"),
            "nodeTitle": delta.get("nodeTitle"),
            "nodeDescription": delta.get("nodeDescription"),
        }
        bullets.append(f"- 当前节点：\n{indent_block(format_current_node(node_slice))}")
    files = delta.get("files")
    if isinstance(files, list) and files:
        bullets.extend(_format_worker_file_delta_bullets(files))
    state = delta.get("state")
    if state:
        bullets.append(f"- 事件状态：\n{indent_block(format_state(state))}")
    prior = delta.get("priorOutputs")
    if isinstance(prior, dict) and prior:
        bullets.append(f"- 上游节点结果：\n{indent_block(format_prior_outputs(prior))}")
    guidance = delta.get("userGuidance")
    if guidance:
        bullets.append(f"- 用户说明：\n{indent_block(format_guidance_items(guidance))}")
    queued = delta.get("queuedUserGuidance")
    if queued:
        bullets.append(
            f"- 排队中的用户说明：\n{indent_block(format_guidance_items(queued))}"
        )
    schema = delta.get("businessSchema")
    if isinstance(schema, dict) and schema:
        bullets.append(
            f"- 业务数据：\n{indent_block(format_worker_business_schema(schema))}"
        )
    memories = delta.get("agentMemories")
    if isinstance(memories, list) and memories:
        bullets.append(f"- 历史经验：\n{indent_block(_format_agent_memories(memories))}")
    body = "\n".join(bullets)
    if extra_sections:
        body = (
            "\n\n".join([body, *extra_sections])
            if body
            else "\n\n".join(extra_sections)
        )
    return section("【本轮变更】", body)


def assemble_worker_prompt_nl(
    *,
    full_context: dict[str, Any],
    session: AgentSessionRecord | None,
    node_id: str,
    stable_digest: str,
    allow_delta: bool,
    event_id: str | None = None,
    data_source_id: str | None = None,
    run_id: str | None = None,
) -> str:
    extra: list[str] = []
    if event_id:
        scope = format_event_scope_section(
            event_id=event_id,
            node_id=node_id,
            run_id=run_id,
        )
        if scope:
            extra.append(scope)

    mode, context = apply_worker_context_mode(
        full_context,
        session=session,
        node_id=node_id,
        stable_digest=stable_digest,
        allow_delta=allow_delta,
    )
    parts: list[str] = [WORKER_PROMPT_HEADER, f"技能：{WORKER_SKILL_NAME}"]
    parts.extend(["", ""])
    if mode == "delta":
        parts.append(WORKER_DELTA_NOTICE)
        parts.append("")
        delta_body = format_worker_delta_context(context, extra_sections=extra or None)
        if delta_body:
            parts.append(delta_body)
    else:
        for block in format_worker_full_context(context, extra_sections=extra or None):
            parts.append(block)
            parts.append("")
    text = "\n".join(parts).strip()
    return f"{text}\n" if text else ""


def prepare_worker_prompt_nl(
    *,
    full_context: dict[str, Any],
    session: AgentSessionRecord | None,
    node_id: str,
    stable_digest: str,
    allow_delta: bool,
    event_id: str | None = None,
    data_source_id: str | None = None,
    run_id: str | None = None,
) -> str:
    prompt = assemble_worker_prompt_nl(
        full_context=full_context,
        session=session,
        node_id=node_id,
        stable_digest=stable_digest,
        allow_delta=allow_delta,
        event_id=event_id,
        data_source_id=data_source_id,
        run_id=run_id,
    )
    if session is not None:
        update_session_context_digest(
            session, stable_digest=stable_digest, node_id=node_id
        )
    return prompt
