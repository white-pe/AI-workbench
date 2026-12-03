from __future__ import annotations

from linli_workbench.core.exceptions import AppError
from linli_workbench.domain.message_routing import is_human_member
from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import Member, MessageAgent, MessageMention, WorkflowStep

WORKFLOW_STEP_LABELS_AWAITING_USER = frozenset(
    {"待用户处理", "执行失败", "执行受阻"}
)

_DIGITAL_KINDS = frozenset({"manager", "agent"})


def _is_pre_execution_lifecycle(record: EventRecord) -> bool:
    return record.lifecycle in (
        EventLifecycle.DRAFT,
        EventLifecycle.ESTABLISHING,
        EventLifecycle.AWAITING_CONFIRMATION,
    )


def human_user_id_from_member_id(member_id: str) -> int | None:
    if not member_id.startswith("u-"):
        return None
    try:
        return int(member_id[2:])
    except ValueError:
        return None


def is_workflow_step_executing(step: WorkflowStep) -> bool:
    if step.state != "active":
        return False
    label = (step.statusLabel or "").strip()
    return label not in WORKFLOW_STEP_LABELS_AWAITING_USER


def _manager_is_running(record: EventRecord) -> bool:
    for message in record.messages:
        if not isinstance(message, MessageAgent):
            continue
        if message.actorType == "manager" and message.status == "running":
            return True
    return False


def _worker_step_by_agent_id(record: EventRecord, agent_id: str) -> WorkflowStep | None:
    for step in record.workflow:
        if step.agentId == agent_id:
            return step
    return None


def _worker_is_running_message(record: EventRecord, agent_id: str) -> bool:
    for message in record.messages:
        if not isinstance(message, MessageAgent):
            continue
        if message.actorType != "agent":
            continue
        if message.agentId == agent_id and message.status == "running":
            return True
    return False


def _worker_block_reason(record: EventRecord, member: Member) -> str | None:
    if _is_pre_execution_lifecycle(record):
        return "not_started"
    step = _worker_step_by_agent_id(record, member.id)
    if step is not None and is_workflow_step_executing(step):
        return "executing"
    if _worker_is_running_message(record, member.id):
        return "executing"
    return None


def apply_mention_states(
    members: list[Member],
    record: EventRecord,
    *,
    current_user_id: int | None,
) -> list[Member]:
    manager_running = _manager_is_running(record)
    result: list[Member] = []

    for member in members:
        mentionable = True
        block_reason: str | None = None

        if is_human_member(member):
            uid = human_user_id_from_member_id(member.id)
            if current_user_id is not None and uid == current_user_id:
                mentionable = False
                block_reason = "self"
        elif _is_manager_member_simple(member, record):
            if manager_running:
                mentionable = False
                block_reason = "executing"
        else:
            worker_reason = _worker_block_reason(record, member)
            if worker_reason is not None:
                mentionable = False
                block_reason = worker_reason

        result.append(
            member.model_copy(
                update={
                    "mentionable": mentionable,
                    "mention_block_reason": block_reason,
                }
            )
        )

    return result


def _is_manager_member_simple(member: Member, record: EventRecord) -> bool:
    if record.manager_id and member.id == record.manager_id:
        return True
    role = (member.role or "").lower()
    if "manager" in role or member.role == "Manager":
        return True
    return (member.tag or "").lower() == "manager"


def _members_by_id(members: list[Member]) -> dict[str, Member]:
    return {m.id: m for m in members}


def block_reason_label(reason: str | None) -> str:
    if reason == "executing":
        return "执行中"
    if reason == "not_started":
        return "尚未执行"
    if reason == "self":
        return "自己"
    return ""


def assert_single_digital_mention(mentions: list[MessageMention]) -> None:
    digital = [m for m in mentions if m.target_kind in _DIGITAL_KINDS]
    if len(digital) > 1:
        names = "、".join(m.display_name for m in digital)
        raise AppError(f"一条消息最多 @ 一位 Manager 或业务 Agent（当前：{names}）", status_code=400)


def validate_mentions_for_send(
    mentions: list[MessageMention],
    members: list[Member],
) -> None:
    if not mentions:
        return

    assert_single_digital_mention(mentions)

    by_id = _members_by_id(members)
    for mention in mentions:
        member = by_id.get(mention.target_id)
        if member is None:
            raise AppError(f"无法 @ 未知成员：{mention.display_name}", status_code=400)
        if member.mentionable:
            continue
        reason = block_reason_label(member.mention_block_reason)
        if reason:
            raise AppError(f"「{member.name}」{reason}，暂不可 @", status_code=400)
        raise AppError(f"「{member.name}」暂不可 @", status_code=400)
