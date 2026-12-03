from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from linli_workbench.core.config import copaw_skills_dir, get_settings
from linli_workbench.domain.state_machine import EventLifecycle, LIFECYCLE_LABELS
from linli_workbench.domain.workflow_spec import AgentSessionRecord, WorkflowNode

ProtocolRole = Literal["worker", "manager", "manager_converter"]

_SKILL_FILENAMES: dict[ProtocolRole, str] = {
    "worker": "linli_workbench_worker.md",
    "manager": "linli_workbench_manager.md",
    "manager_converter": "linli_workbench_manager_converter.md",
}

_SKILL_DIR_NAMES: dict[ProtocolRole, str] = {
    "worker": "linli_workbench_worker",
    "manager": "linli_workbench_manager",
    "manager_converter": "linli_workbench_manager_converter",
}

_BRIEF_SECTION_NUMBERS: dict[ProtocolRole, tuple[str, ...]] = {
    "worker": ("0", "9"),
    "manager": ("0", "7"),
}

MANAGER_SKILL_NAME = "linli_workbench_manager"
WORKER_SKILL_NAME = "linli_workbench_worker"
MANAGER_CONVERTER_SKILL_NAME = "linli_workbench_manager_converter"

CONVERTER_PROMPT_MARKER = "【麟鲤工作台 · 协议转换】"

WORKBENCH_PROTOCOL_MARKERS = (
    "【麟鲤工作台",
    "技能：linli_workbench_manager",
    "技能：linli_workbench_manager_converter",
    "技能：linli_workbench_worker",
    "【麟鲤工作台 · 规划任务】",
    "【麟鲤工作台 · 节点任务】",
    "protocolSkillPath",
    "protocolBrief",
    "contextMode",
    "agent_result",
    "manager_plan",
    "后端节点上下文",
)

_DELTA_INTRO_LINE = (
    "contextMode=delta：稳定字段已在本 session 上一轮提供；本轮仅读 JSON 内 delta；输出契约不变。"
)


def common_skills_dir() -> Path:
    return copaw_skills_dir()


def skill_dir_name(role: ProtocolRole) -> str:
    return _SKILL_DIR_NAMES[role]


def protocol_skill_path(agent_id: str, role: ProtocolRole) -> str:
    root = get_settings().copaw_workspace_root
    skill_dir = _SKILL_DIR_NAMES[role]
    return f"{root}/{agent_id}/skills/{skill_dir}/SKILL.md"


def is_workbench_protocol_prompt(task_text: str) -> bool:
    return CONVERTER_PROMPT_MARKER in task_text or any(
        marker in task_text for marker in WORKBENCH_PROTOCOL_MARKERS
    )


def _read_skill_markdown(role: ProtocolRole) -> str:
    path = copaw_skills_dir() / skill_dir_name(role) / "SKILL.md"
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _extract_sections(markdown: str, section_numbers: tuple[str, ...]) -> str:
    if not markdown.strip():
        return ""
    pattern = re.compile(r"^## (\d+)\.\s+(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(markdown))
    if not matches:
        return markdown.strip()[:2000]

    wanted = set(section_numbers)
    parts: list[str] = []
    for index, match in enumerate(matches):
        number = match.group(1)
        if number not in wanted:
            continue
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
        chunk = markdown[start:end].strip()
        if chunk:
            parts.append(chunk)

    if not parts:
        return markdown.strip()[:2000]
    return "\n\n".join(parts)


@lru_cache(maxsize=4)
def protocol_brief(role: ProtocolRole) -> str:
    raw = _read_skill_markdown(role)
    brief = _extract_sections(raw, _BRIEF_SECTION_NUMBERS[role])
    return brief.strip()


def _mention_contract_hint() -> dict[str, Any]:
    return {
        "optional": True,
        "itemFields": {
            "targetKind": "user",
            "targetId": "u-{userId} from sessionUsers",
        },
        "rules": [
            "only targetKind=user",
            "targetId must be in sessionUsers",
            "do not send displayName; platform resolves names",
        ],
    }


def worker_output_contract() -> dict[str, Any]:
    return {
        "type": "agent_result",
        "required": ["type", "status", "summary"],
        "statuses": ["OK", "NEED_HUMAN", "BLOCKED", "FAILED"],
        "handoffFields": ["requestedStateAction", "routing"],
        "routingValues": ["pass", "revise", "escalate"],
        "mentions": _mention_contract_hint(),
        "forbiddenPatterns": [
            "write agent_result.json as protocol delivery",
            "structuredData.routing",
        ],
    }


def manager_output_contract() -> dict[str, Any]:
    return {
        "allowedTypes": ["manager_plan", "manager_clarification"],
        "manager_plan": {
            "type": "manager_plan",
            "required": ["type", "planningText", "riskReview", "workflowSpec"],
            "workflowSpecFields": [
                "version",
                "event_id",
                "entry",
                "nodes",
                "edges",
                "security",
                "metadata",
            ],
            "workflowSpecNodeOptional": {
                "mentions": _mention_contract_hint(),
                "allowedReadRefs": {
                    "optional": True,
                    "description": "本节点可读的业务表 ref，如 schema.orders；不需要读库则省略或 []",
                },
                "allowedWriteOperations": {
                    "optional": True,
                    "description": "本节点可写的 operation，如 schema.orders.upsert；不需要写库则省略或 []",
                },
            },
        },
        "manager_clarification": {
            "type": "manager_clarification",
            "required": ["type", "clarificationText"],
            "optional": ["questions", "missingInfo"],
            "forbidden": ["workflowSpec"],
        },
        "forbiddenPatterns": ["write manager_plan to disk instead of inline json"],
    }


def worker_protocol_intro_lines(*, delta: bool = False) -> list[str]:
    lines = [
        "【麟鲤工作台节点协议】只执行当前节点，不编排下游。",
        "建议 read_file protocolSkillPath（若存在）；遵守上文 protocolBrief 与下文 JSON 内 outputContract。",
        "执行顺序：读 state → 校验 lifecycle/currentNodeId → 完成任务 → 最终回复仅一个 fenced json（type=agent_result）。",
        "禁止：用 write_file 写 agent_result.json 代替最终回复；自造 outputs/metadata 等顶层字段。",
        "有 condition 出边的节点：status=OK 且 handoff.routing 与边上条件一致；routing 勿写入 structuredData。",
        "最终验收邮件由系统发送给任务创建用户邮箱；不要臆造或输出 humanConfirmation/finalReviewer 邮箱字段。",
        "完整示例见 protocolSkillPath（建议 read_file）。",
    ]
    if delta:
        lines.append(_DELTA_INTRO_LINE)
    return lines


def manager_protocol_intro_lines(*, customs: bool, delta: bool = False) -> list[str]:
    if customs:
        base = [
            "【麟鲤工作台规划协议】你是麟鲤报关协同 Manager。",
            "建议 read_file protocolSkillPath（若存在）；遵守上文 protocolBrief 与下文 JSON 内 outputContract。",
        ]
    else:
        base = [
            "【麟鲤工作台规划协议】你是麟鲤工作台通用协作编排 Manager。",
            "建议 read_file protocolSkillPath（若存在）；遵守上文 protocolBrief 与下文 JSON 内 outputContract。",
        ]
    base.extend(
        [
            "任务目标/范围/交付/约束明显缺失时：只输出 type=manager_clarification（含 clarificationText），禁止 workflowSpec。",
            "信息足够时：输出 type=manager_plan；workflowSpec 只能使用 candidateAgents 中的 agent id。",
            "最终回复仅一个 fenced json；禁止 write_file 将协议 JSON 写入磁盘代替 inline JSON。",
            "workflowSpec.nodes[].title 只写步骤标题；负责人写入 agent_name，不要写 @执行人员。",
            "事件已绑定业务数据库时：在【业务数据库】段查看可用表与 ref/operation；仅对需要读写的节点填写 allowedReadRefs / allowedWriteOperations，其余节点保持 [] 或省略。",
            "分叉节点：condition 边仅支持 routing == 'pass'|'revise'|'escalate'；分支节点须显式 rejoin 出边。",
            "完整示例见 protocolSkillPath（建议 read_file）。",
        ]
    )
    if delta:
        base.append(_DELTA_INTRO_LINE)
    return base


def prune_empty_context(value: Any) -> Any:
    if isinstance(value, dict):
        pruned: dict[str, Any] = {}
        for key, item in value.items():
            cleaned = prune_empty_context(item)
            if cleaned is None:
                continue
            if cleaned == [] or cleaned == {}:
                continue
            pruned[key] = cleaned
        return pruned
    if isinstance(value, list):
        items = [prune_empty_context(item) for item in value]
        return [item for item in items if item is not None and item != [] and item != {}]
    return value


def _canonical_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def stable_context_digest(payload: Any) -> str:
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _files_digest(files: list[dict]) -> list[dict]:
    entries: list[dict] = []
    for item in files:
        entries.append(
            {
                "fileId": item.get("fileId") or item.get("id"),
                "signedUrlExpiresAt": item.get("signedUrlExpiresAt"),
            }
        )
    return sorted(entries, key=lambda row: str(row.get("fileId") or ""))


def prior_outputs_for_prompt(
    outputs: dict[str, Any],
    *,
    completed_node_ids: list[str],
    current_node_id: str,
    include_current_retry: bool,
    current_agent_id: str | None = None,
    node_agent_by_id: dict[str, str] | None = None,
    omit_same_agent_upstream: bool = False,
    node_title_by_id: dict[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    slim: dict[str, dict[str, Any]] = {}
    agent_map = node_agent_by_id or {}
    titles = node_title_by_id or {}
    for node_id, output in outputs.items():
        if str(node_id).startswith("__"):
            continue
        if not isinstance(output, dict):
            continue
        is_completed = node_id in completed_node_ids
        is_current_retry = include_current_retry and node_id == current_node_id
        if not is_completed and not is_current_retry:
            continue
        upstream_agent_id = agent_map.get(node_id)
        if (
            omit_same_agent_upstream
            and upstream_agent_id is not None
            and current_agent_id is not None
            and upstream_agent_id == current_agent_id
        ):
            continue
        handoff = output.get("handoff") if isinstance(output.get("handoff"), dict) else {}
        entry: dict[str, Any] = {
            "status": output.get("status"),
            "summary": output.get("summary") or output.get("text") or "",
        }
        title = titles.get(node_id)
        if title:
            entry["nodeTitle"] = title
        notes = handoff.get("notes") if isinstance(handoff, dict) else None
        if notes and str(notes).strip():
            entry["handoffNotes"] = str(notes).strip()
        slim[node_id] = entry
    return slim


def human_action_for_prompt(action: dict) -> dict[str, Any]:
    allowed = (
        "id",
        "nodeId",
        "agentId",
        "status",
        "summary",
        "questions",
        "resolutionText",
        "resolved",
        "actionType",
    )
    return {key: action[key] for key in allowed if key in action and action[key] is not None}


def agent_catalog_entry_for_prompt(agent: Any) -> dict[str, Any]:
    if hasattr(agent, "model_dump"):
        data = agent.model_dump(by_alias=True)
    elif isinstance(agent, dict):
        data = agent
    else:
        data = vars(agent)
    return {
        key: data[key]
        for key in ("id", "name", "role", "tag", "description")
        if key in data
    }


def manager_entry_for_prompt(manager: Any) -> dict[str, Any]:
    if hasattr(manager, "model_dump"):
        data = manager.model_dump(by_alias=True)
    elif isinstance(manager, dict):
        data = manager
    else:
        data = vars(manager)
    return {
        key: data[key]
        for key in ("id", "name", "role", "tag", "description")
        if key in data
    }


def state_snapshot_for_prompt(
    *,
    lifecycle: EventLifecycle,
    confirmed: bool,
    workflow_id: str | None,
    workflow_version: int | None,
    run_id: str | None,
    current_node_id: str | None,
    completed_node_ids: list[str],
    pending_human_actions: list[dict],
    latest_user_resolution: dict | None,
    last_agent_result_status: str | None,
) -> dict[str, Any]:
    state: dict[str, Any] = {
        "lifecycle": lifecycle.value,
        "lifecycleLabel": LIFECYCLE_LABELS[lifecycle],
        "confirmed": confirmed,
        "currentNodeId": current_node_id,
    }
    if confirmed:
        if workflow_id is not None:
            state["workflowId"] = workflow_id
        if workflow_version is not None:
            state["workflowVersion"] = workflow_version
        if run_id is not None:
            state["runId"] = run_id
    if lifecycle in (
        EventLifecycle.AWAITING_CONFIRMATION,
        EventLifecycle.EXECUTING,
        EventLifecycle.AWAITING_ACCEPTANCE,
        EventLifecycle.COMPLETED,
    ):
        if workflow_id is not None:
            state["workflowId"] = workflow_id
        if workflow_version is not None:
            state["workflowVersion"] = workflow_version
    if completed_node_ids:
        state["completedNodeIds"] = completed_node_ids
    if pending_human_actions:
        state["pendingHumanActions"] = [human_action_for_prompt(item) for item in pending_human_actions]
    if latest_user_resolution is not None:
        state["latestUserResolution"] = human_action_for_prompt(latest_user_resolution)
    if last_agent_result_status is not None:
        state["lastAgentResultStatus"] = last_agent_result_status
    return state


def _worker_stable_payload(
    *,
    event_id: str,
    task_text: str,
    files: list[dict],
    node: WorkflowNode,
    protocol_skill_path_value: str,
    output_contract: dict[str, Any],
    mode: str | None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "eventId": event_id,
        "taskText": task_text,
        "files": files,
        "nodeId": node.id,
        "nodeTitle": node.title,
        "nodeDescription": node.description,
        "agentId": node.agent_id,
        "agentName": node.agent_name,
        "inputs": node.inputs,
        "outputs": node.outputs,
        "protocolSkillPath": protocol_skill_path_value,
        "outputContract": output_contract,
    }
    if mode and mode != "collaborative":
        payload["mode"] = mode
    return payload


def _manager_stable_payload(
    *,
    event_id: str,
    task_text: str,
    manager: dict[str, Any],
    candidate_agents: list[dict],
    files: list[dict],
    protocol_skill_path_value: str,
    output_contract: dict[str, Any],
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "eventId": event_id,
        "taskText": task_text,
        "manager": manager,
        "candidateAgents": candidate_agents,
        "files": files,
        "protocolSkillPath": protocol_skill_path_value,
        "outputContract": output_contract,
    }
    return payload


def apply_context_mode(
    full_context: dict[str, Any],
    *,
    session: AgentSessionRecord | None,
    node_id: str | None,
    stable_digest: str,
    allow_delta: bool,
) -> dict[str, Any]:
    if not allow_delta or session is None or not session.last_context_stable_digest:
        return {"contextMode": "full", **full_context}

    if session.last_context_stable_digest != stable_digest:
        return {"contextMode": "full", **full_context}

    volatile_keys = (
        "state",
        "priorOutputs",
        "userGuidance",
        "queuedUserGuidance",
        "pendingHumanActions",
        "latestUserResolution",
    )
    delta: dict[str, Any] = {}
    for key in volatile_keys:
        if key in full_context:
            delta[key] = full_context[key]

    event_id = full_context.get("eventId")
    anchor_node_id = node_id or full_context.get("nodeId")

    if node_id is not None and session.last_context_node_id != node_id:
        for key in (
            "nodeTitle",
            "nodeDescription",
            "agentId",
            "agentName",
            "inputs",
            "outputs",
        ):
            if key in full_context:
                delta[key] = full_context[key]

    if not delta:
        return {"contextMode": "full", **full_context}

    result: dict[str, Any] = {
        "contextMode": "delta",
        "eventId": event_id,
        "delta": prune_empty_context(delta),
    }
    if anchor_node_id is not None:
        result["nodeId"] = anchor_node_id
    return prune_empty_context(result)


def update_session_context_digest(
    session: AgentSessionRecord,
    *,
    stable_digest: str,
    node_id: str | None,
) -> None:
    session.last_context_stable_digest = stable_digest
    session.last_context_node_id = node_id


def build_worker_full_context(
    *,
    event_id: str,
    node: WorkflowNode,
    task_text: str,
    files: list[dict],
    mode: str | None,
    state: dict[str, Any],
    prior_outputs: dict[str, Any],
    user_guidance: list[dict],
    queued_user_guidance: list[dict],
    protocol_skill_path_value: str,
) -> dict[str, Any]:
    context: dict[str, Any] = {
        "eventId": event_id,
        "nodeId": node.id,
        "nodeTitle": node.title,
        "nodeDescription": node.description,
        "agentId": node.agent_id,
        "agentName": node.agent_name,
        "taskText": task_text,
        "inputs": node.inputs,
        "outputs": node.outputs,
        "files": files,
        "state": state,
        "priorOutputs": prior_outputs,
        "protocolSkillPath": protocol_skill_path_value,
        "outputContract": worker_output_contract(),
    }
    if mode and mode != "collaborative":
        context["mode"] = mode
    if user_guidance:
        context["userGuidance"] = user_guidance
    if queued_user_guidance:
        context["queuedUserGuidance"] = queued_user_guidance
    return prune_empty_context(context)


def build_manager_full_context(
    *,
    event_id: str,
    task_text: str,
    manager: dict[str, Any],
    candidate_agents: list[dict],
    files: list[dict],
    state: dict[str, Any],
    protocol_skill_path_value: str,
    user_messages: list[dict[str, str]] | None = None,
    draft_workflow_spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "eventId": event_id,
        "taskText": task_text,
        "manager": manager,
        "candidateAgents": candidate_agents,
        "files": files,
        "state": state,
        "protocolSkillPath": protocol_skill_path_value,
        "outputContract": manager_output_contract(),
    }
    if user_messages:
        payload["userMessages"] = user_messages
    if draft_workflow_spec:
        payload["draftWorkflowSpec"] = draft_workflow_spec
    return prune_empty_context(payload)


def files_minimal_for_prompt(files: list[dict]) -> list[dict[str, str]]:
    minimal: list[dict[str, str]] = []
    for item in files:
        if item.get("workspaceLocalPath"):
            continue
        source = item.get("source")
        if source not in (None, "upload"):
            continue
        name = item.get("name") or item.get("fileName") or "未命名文件"
        url = (
            item.get("downloadUrl")
            or item.get("accessUrl")
            or item.get("signedDownloadUrl")
            or ""
        )
        if not str(url).strip():
            continue
        minimal.append(
            {
                "name": str(name),
                "downloadUrl": str(url).strip(),
                "source": "upload",
            }
        )
    return minimal


def files_minimal_for_worker_prompt(files: list[dict]) -> list[dict[str, str]]:
    minimal: list[dict[str, str]] = []
    for item in files:
        name = item.get("name") or item.get("fileName") or "未命名文件"
        local_path = item.get("workspaceLocalPath")
        if local_path and str(local_path).strip():
            minimal.append(
                {
                    "name": str(name),
                    "workspaceLocalPath": str(local_path).strip(),
                    "source": item.get("source") or "artifact",
                }
            )
            continue
        if item.get("source") != "upload":
            continue
        url = (
            item.get("downloadUrl")
            or item.get("accessUrl")
            or item.get("signedDownloadUrl")
            or ""
        )
        if not str(url).strip():
            continue
        minimal.append(
            {
                "name": str(name),
                "downloadUrl": str(url).strip(),
                "source": "upload",
            }
        )
    return minimal


def files_minimal_for_manager_prompt(files: list[dict]) -> list[dict[str, str]]:
    return files_minimal_for_prompt(files)


def build_manager_prompt_context(
    *,
    task_text: str,
    candidate_agents: list[dict],
    files: list[dict],
    state: dict[str, Any],
    user_messages: list[dict[str, str]] | None = None,
    draft_workflow_spec: dict[str, Any] | None = None,
    session_users: list[dict[str, str]] | None = None,
    business_data: dict[str, Any] | None = None,
    manager_memories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "taskText": task_text,
        "candidateAgents": candidate_agents,
        "files": files_minimal_for_prompt(files),
        "state": state,
    }
    if session_users:
        payload["sessionUsers"] = session_users
    if user_messages:
        payload["userMessages"] = user_messages
    if draft_workflow_spec:
        payload["draftWorkflowSpec"] = draft_workflow_spec
    if business_data:
        payload["businessData"] = business_data
    if manager_memories:
        payload["managerMemories"] = manager_memories
    return prune_empty_context(payload)


def _manager_nl_files_digest(files: list[dict]) -> list[dict]:
    entries: list[dict] = []
    for item in files:
        entries.append(
            {
                "name": item.get("name"),
                "downloadUrl": item.get("downloadUrl"),
            }
        )
    return sorted(entries, key=lambda row: str(row.get("name") or ""))


def _session_users_digest(session_users: list[dict[str, str]] | None) -> list[dict[str, str]]:
    if not session_users:
        return []
    return sorted(
        [
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "description": item.get("description"),
            }
            for item in session_users
        ],
        key=lambda row: str(row.get("id") or ""),
    )


def manager_prompt_stable_digest(
    *,
    event_id: str,
    task_text: str,
    candidate_agents: list[dict],
    files: list[dict],
    session_users: list[dict[str, str]] | None = None,
    data_source_id: str | None = None,
) -> str:
    minimal_files = files_minimal_for_prompt(files)
    payload: dict[str, Any] = {
        "eventId": event_id,
        "taskText": task_text,
        "candidateAgents": candidate_agents,
        "files": minimal_files,
        "sessionUsers": _session_users_digest(session_users),
    }
    if data_source_id:
        payload["dataSourceId"] = data_source_id
    payload["filesDigest"] = _manager_nl_files_digest(minimal_files)
    return stable_context_digest(payload)


_MANAGER_VOLATILE_KEYS = ("state", "userMessages", "draftWorkflowSpec", "managerMemories")


def apply_manager_context_mode(
    full_context: dict[str, Any],
    *,
    session: AgentSessionRecord | None,
    stable_digest: str,
    allow_delta: bool,
) -> tuple[Literal["full", "delta"], dict[str, Any]]:
    if not allow_delta or session is None or not session.last_context_stable_digest:
        return "full", full_context

    if session.last_context_stable_digest != stable_digest:
        return "full", full_context

    delta: dict[str, Any] = {}
    for key in _MANAGER_VOLATILE_KEYS:
        if key in full_context:
            delta[key] = full_context[key]

    if not delta:
        return "full", full_context

    result: dict[str, Any] = {"delta": prune_empty_context(delta)}
    return "delta", result


_WORKER_VOLATILE_KEYS = (
    "state",
    "priorOutputs",
    "userGuidance",
    "queuedUserGuidance",
    "businessSchema",
    "files",
    "agentMemories",
)

_WORKER_NODE_KEYS = ("nodeId", "nodeTitle", "nodeDescription")


def build_worker_prompt_context(
    *,
    node_id: str,
    node_title: str,
    node_description: str | None,
    files: list[dict],
    state: dict[str, Any],
    prior_outputs: dict[str, Any],
    user_guidance: list[dict] | None = None,
    queued_user_guidance: list[dict] | None = None,
    mode: str | None = None,
    business_schema: dict[str, Any] | None = None,
    session_users: list[dict[str, str]] | None = None,
    agent_memories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "nodeId": node_id,
        "nodeTitle": node_title,
        "nodeDescription": node_description or "",
        "files": files_minimal_for_worker_prompt(files),
        "state": state,
        "priorOutputs": prior_outputs,
    }
    if session_users:
        payload["sessionUsers"] = session_users
    if mode and mode != "collaborative":
        payload["mode"] = mode
    if user_guidance:
        payload["userGuidance"] = user_guidance
    if queued_user_guidance:
        payload["queuedUserGuidance"] = queued_user_guidance
    if business_schema:
        payload["businessSchema"] = business_schema
    if agent_memories:
        payload["agentMemories"] = agent_memories
    return prune_empty_context(payload)


def _minimal_deliverables_digest(files: list[dict]) -> list[dict]:
    entries: list[dict] = []
    for item in files:
        local_path = item.get("workspaceLocalPath")
        if not local_path or not str(local_path).strip():
            continue
        entries.append(
            {
                "name": item.get("name") or item.get("fileName") or "未命名文件",
                "workspaceLocalPath": str(local_path).strip(),
            }
        )
    return sorted(
        entries,
        key=lambda row: (
            str(row.get("name") or ""),
            str(row.get("workspaceLocalPath") or ""),
        ),
    )


def _minimal_files_digest(files: list[dict]) -> list[dict]:
    entries: list[dict] = []
    for item in files:
        entries.append(
            {
                "name": item.get("name"),
                "downloadUrl": item.get("downloadUrl"),
            }
        )
    return sorted(entries, key=lambda row: str(row.get("name") or ""))


def worker_prompt_stable_digest(
    *,
    event_id: str,
    files: list[dict],
    mode: str | None = None,
    session_users: list[dict[str, str]] | None = None,
) -> str:
    minimal_files = files_minimal_for_prompt(files)
    payload: dict[str, Any] = {
        "eventId": event_id,
        "files": minimal_files,
        "sessionUsers": _session_users_digest(session_users),
    }
    if mode and mode != "collaborative":
        payload["mode"] = mode
    payload["filesDigest"] = _minimal_files_digest(minimal_files)
    payload["deliverablesDigest"] = _minimal_deliverables_digest(files)
    return stable_context_digest(payload)


def apply_worker_context_mode(
    full_context: dict[str, Any],
    *,
    session: AgentSessionRecord | None,
    node_id: str,
    stable_digest: str,
    allow_delta: bool,
) -> tuple[Literal["full", "delta"], dict[str, Any]]:
    if not allow_delta or session is None or not session.last_context_stable_digest:
        return "full", full_context

    if session.last_context_stable_digest != stable_digest:
        return "full", full_context

    delta: dict[str, Any] = {}
    for key in _WORKER_VOLATILE_KEYS:
        if key in full_context:
            delta[key] = full_context[key]

    if session.last_context_node_id != node_id:
        for key in _WORKER_NODE_KEYS:
            if key in full_context:
                delta[key] = full_context[key]

    if not delta:
        return "full", full_context

    return "delta", prune_empty_context(delta)


def format_workbench_protocol_prompt(
    intro_lines: list[str],
    role: ProtocolRole,
    context: dict[str, Any],
    *,
    include_brief: bool = True,
) -> str:
    parts: list[str] = [*intro_lines, ""]
    if include_brief and context.get("contextMode") != "delta":
        parts.extend(["---", protocol_brief(role), "---", ""])
    parts.extend(
        [
            "```json",
            json.dumps(context, ensure_ascii=False, separators=(",", ":")),
            "```",
        ]
    )
    return "\n".join(parts)


def assemble_worker_prompt(
    intro_lines: list[str],
    *,
    full_context: dict[str, Any],
    session: AgentSessionRecord | None,
    node_id: str,
    stable_digest: str,
    allow_delta: bool,
) -> str:
    context = apply_context_mode(
        full_context,
        session=session,
        node_id=node_id,
        stable_digest=stable_digest,
        allow_delta=allow_delta,
    )
    return format_workbench_protocol_prompt(
        intro_lines,
        "worker",
        context,
        include_brief=context.get("contextMode") != "delta",
    )


def assemble_manager_prompt(
    intro_lines: list[str],
    *,
    full_context: dict[str, Any],
    session: AgentSessionRecord | None,
    stable_digest: str,
    allow_delta: bool,
) -> str:
    context = apply_context_mode(
        full_context,
        session=session,
        node_id=None,
        stable_digest=stable_digest,
        allow_delta=allow_delta,
    )
    return format_workbench_protocol_prompt(
        intro_lines,
        "manager",
        context,
        include_brief=context.get("contextMode") != "delta",
    )


def worker_stable_digest(
    *,
    event_id: str,
    task_text: str,
    files: list[dict],
    node: WorkflowNode,
    protocol_skill_path_value: str,
    mode: str | None,
) -> str:
    payload = _worker_stable_payload(
        event_id=event_id,
        task_text=task_text,
        files=files,
        node=node,
        protocol_skill_path_value=protocol_skill_path_value,
        output_contract=worker_output_contract(),
        mode=mode,
    )
    payload["filesDigest"] = _files_digest(files)
    return stable_context_digest(payload)


def manager_stable_digest(
    *,
    event_id: str,
    task_text: str,
    manager: dict[str, Any],
    candidate_agents: list[dict],
    files: list[dict],
    protocol_skill_path_value: str,
) -> str:
    payload = _manager_stable_payload(
        event_id=event_id,
        task_text=task_text,
        manager=manager,
        candidate_agents=candidate_agents,
        files=files,
        protocol_skill_path_value=protocol_skill_path_value,
        output_contract=manager_output_contract(),
    )
    payload["filesDigest"] = _files_digest(files)
    return stable_context_digest(payload)
