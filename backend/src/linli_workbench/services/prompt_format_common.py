from __future__ import annotations

import json
from typing import Any


def section(title: str, body: str) -> str:
    text = body.strip()
    if not text:
        return ""
    return f"{title}\n{text}"


def indent_block(text: str) -> str:
    return "\n".join(f"  {line}" for line in text.splitlines())


def format_files_minimal(files: list[dict[str, str]]) -> str:
    lines: list[str] = []
    for item in files:
        name = item.get("name") or "未命名文件"
        url = item.get("downloadUrl") or ""
        lines.append(f"- {name}：{url}")
    return "\n".join(lines)


def format_deliverables_minimal(files: list[dict[str, str]]) -> str:
    lines: list[str] = []
    for item in files:
        name = item.get("name") or "未命名文件"
        path = item.get("workspaceLocalPath") or ""
        lines.append(f"- {name}：{path}")
    return "\n".join(lines)


def format_user_messages(messages: list[dict[str, str]]) -> str:
    lines: list[str] = []
    for index, item in enumerate(messages, start=1):
        at = item.get("at") or ""
        text = item.get("text") or ""
        prefix = f"[{at}] " if at else ""
        lines.append(f"{index}. {prefix}{text}")
    return "\n".join(lines)


def format_guidance_items(items: list[dict]) -> str:
    lines: list[str] = []
    for index, item in enumerate(items, start=1):
        text = item.get("text") or ""
        lines.append(f"{index}. {text}")
    return "\n".join(lines)


def format_state(state: dict[str, Any]) -> str:
    lines: list[str] = []
    lifecycle_label = state.get("lifecycleLabel") or ""
    lifecycle = state.get("lifecycle") or ""
    if lifecycle_label or lifecycle:
        if lifecycle:
            lines.append(f"当前阶段：{lifecycle_label}（{lifecycle}）")
        else:
            lines.append(f"当前阶段：{lifecycle_label}")
    confirmed = state.get("confirmed")
    if confirmed is not None:
        lines.append(f"是否已确认规划：{'是' if confirmed else '否'}")
    for key, label in (
        ("workflowId", "流程 ID"),
        ("workflowVersion", "流程版本"),
        ("runId", "运行 ID"),
        ("currentNodeId", "当前节点"),
        ("lastAgentResultStatus", "上一 Agent 结果状态"),
    ):
        value = state.get(key)
        if value is not None and value != "":
            lines.append(f"{label}：{value}")
    completed = state.get("completedNodeIds")
    if completed:
        lines.append(f"已完成节点：{', '.join(str(node_id) for node_id in completed)}")
    pending = state.get("pendingHumanActions")
    if pending:
        lines.append("待人工处理：")
        for item in pending:
            summary = item.get("summary") or item.get("id") or ""
            node_id = item.get("nodeId") or ""
            lines.append(f"  - {summary}（节点 {node_id}）".rstrip())
    resolution = state.get("latestUserResolution")
    if resolution:
        text = resolution.get("resolutionText") or resolution.get("summary") or ""
        lines.append(f"最近用户处理：{text}")
    return "\n".join(lines)


def format_prior_outputs(prior_outputs: dict[str, Any]) -> str:
    lines: list[str] = []
    for node_id, output in prior_outputs.items():
        if not isinstance(output, dict):
            continue
        status = output.get("status") or ""
        summary = output.get("summary") or ""
        node_title = output.get("nodeTitle") or ""
        prefix = f"{node_id}"
        if node_title:
            prefix = f"{node_id}（{node_title}）"
        line = f"- {prefix}：{status}，{summary}"
        notes = output.get("handoffNotes")
        if notes and str(notes).strip():
            line += f"\n  备注：{str(notes).strip()}"
        structured = output.get("structuredData")
        if isinstance(structured, dict) and structured:
            line += f"\n{indent_block(format_compact_json_block(structured))}"
        lines.append(line)
    return "\n".join(lines) if lines else "（无）"


def format_compact_json_block(data: Any) -> str:
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"```json\n{body}\n```"


def _format_schema_field_line(field: dict[str, Any]) -> str:
    key = field.get("key") or ""
    field_type = field.get("type") or ""
    meta_parts = [str(field_type)]
    if field.get("required"):
        meta_parts.append("必填")
    enum_values = field.get("enumValues")
    if field_type == "enum" and enum_values:
        meta_parts.append("|".join(str(value) for value in enum_values))
    line = f"{key}({','.join(meta_parts)})"
    description = field.get("description") or ""
    if description:
        line += f": {description}"
    return line


def _format_schema_table_lines(tables: list[Any]) -> list[str]:
    table_lines: list[str] = []
    for table in tables:
        if not isinstance(table, dict):
            continue
        key = table.get("key") or ""
        display = table.get("displayName") or key
        fields = table.get("fields") or []
        field_lines = [
            _format_schema_field_line(field)
            for field in fields
            if isinstance(field, dict) and field.get("key")
        ]
        table_lines.append(f"- {display}（{key}）：{', '.join(field_lines)}")
    return table_lines


def format_business_data_blocks(blocks: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for block in blocks:
        ref = block.get("ref") or "unknown"
        data = block.get("data")
        parts.append(f"- {ref}：\n{format_compact_json_block(data)}")
    return "\n".join(parts)


def format_worker_business_schema(data: dict[str, Any]) -> str:
    lines: list[str] = []
    source = data.get("dataSource")
    if isinstance(source, dict):
        name = source.get("name") or source.get("id") or ""
        ds_id = source.get("id") or ""
        table_count = source.get("tableCount")
        if table_count is not None:
            lines.append(f"数据源：{name}（{ds_id}，{table_count} 张表）")
        else:
            lines.append(f"数据源：{name}（{ds_id}）")
    hints = data.get("workflowHints")
    if isinstance(hints, dict):
        ops = hints.get("allowedOperations")
        if ops:
            lines.append(f"可写操作：{', '.join(str(op) for op in ops)}")
        reads = hints.get("dataReads")
        if reads:
            read_refs: list[str] = []
            for item in reads:
                if isinstance(item, dict):
                    ref = item.get("ref") or ""
                    if ref:
                        read_refs.append(str(ref))
                elif item:
                    read_refs.append(str(item))
            if read_refs:
                lines.append(f"可读 ref：{', '.join(read_refs)}")
    tables = data.get("schemaTables")
    if isinstance(tables, list) and tables:
        table_lines = _format_schema_table_lines(tables)
        if table_lines:
            lines.append("表结构：\n" + "\n".join(table_lines))
    if lines:
        lines.append("读写须通过技能 scripts/bizdb.py（详见技能 §4.3），禁止手写 HTTP。")
    return "\n".join(lines)


def format_manager_business_data(data: dict[str, Any]) -> str:
    lines: list[str] = []
    source = data.get("dataSource")
    if isinstance(source, dict):
        name = source.get("name") or source.get("id") or ""
        binding = source.get("binding") or ""
        table_count = source.get("tableCount")
        if table_count is not None:
            lines.append(f"数据源：{name}（{table_count} 张表，绑定 {binding}）")
        else:
            lines.append(f"数据源：{name}（绑定 {binding}）")
    hints = data.get("workflowHints")
    if isinstance(hints, dict):
        ops = hints.get("allowedOperations")
        if ops:
            lines.append(f"节点可写操作：{', '.join(str(op) for op in ops)}")
        reads = hints.get("dataReads")
        if reads:
            read_parts = []
            for item in reads:
                if isinstance(item, dict):
                    ref = item.get("ref") or ""
                    desc = item.get("description") or ""
                    read_parts.append(f"{ref}（{desc}）" if desc else ref)
                else:
                    read_parts.append(str(item))
            lines.append(f"节点可读：{'; '.join(read_parts)}")
    tables = data.get("schemaTables")
    if isinstance(tables, list) and tables:
        table_lines = _format_schema_table_lines(tables)
        if table_lines:
            lines.append("表结构：\n" + "\n".join(table_lines))
    existing = data.get("existingBusinessRecords")
    if isinstance(existing, dict) and existing:
        lines.append(
            f"已有业务记录：{json.dumps(existing, ensure_ascii=False, separators=(',', ':'))}"
        )
    return "\n".join(lines)
