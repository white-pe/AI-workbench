from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from linli_workbench.domain.execution_state import is_post_execution_lifecycle
from linli_workbench.domain.state_machine import EventLifecycle
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import Member, MessageMention, MessageUserText

MENTION_TRIGGER_RE = re.compile(r"@")

MANAGER_ALIASES = frozenset({"manager", "经理"})
MENTION_NAME_BOUNDARY_RE = re.compile(r"[\s@，,。.;；!?！？\n]")


def _is_exact_member_name_at(remainder: str, name: str) -> bool:
    if not remainder.startswith(name):
        return False
    if len(remainder) == len(name):
        return True
    return bool(MENTION_NAME_BOUNDARY_RE.match(remainder[len(name)]))


def is_human_member(member: Member) -> bool:
    if member.id.startswith("u-"):
        return True
    return member.tag == "用户"


@dataclass
class ResolvedMessageTarget:
    primary: MessageMention | None
    all_mentions: list[MessageMention]
    route: Literal[
        "manager_planning",
        "workflow_default",
        "direct_agent",
        "unsupported",
        "human_only",
    ]
    ignored_mentions: list[MessageMention]


def is_pre_execution_lifecycle(lifecycle: EventLifecycle) -> bool:
    return lifecycle in (
        EventLifecycle.DRAFT,
        EventLifecycle.ESTABLISHING,
        EventLifecycle.AWAITING_CONFIRMATION,
    )


def _member_index(members: list[Member]) -> list[tuple[str, Member]]:
    return sorted(
        ((member.name.strip(), member) for member in members if member.name.strip()),
        key=lambda item: len(item[0]),
        reverse=True,
    )


def _is_manager_member(member: Member, record: EventRecord) -> bool:
    if record.manager_id and member.id == record.manager_id:
        return True
    role = (member.role or "").lower()
    if "manager" in role or member.role == "Manager":
        return True
    tag = (member.tag or "").lower()
    return tag == "manager"


def _mention_from_member(
    member: Member,
    *,
    record: EventRecord,
    display_name: str,
    span_start: int | None = None,
    span_end: int | None = None,
) -> MessageMention:
    if is_human_member(member):
        target_kind: Literal["manager", "agent", "user"] = "user"
    elif _is_manager_member(member, record):
        target_kind = "manager"
    else:
        target_kind = "agent"
    return MessageMention(
        target_kind=target_kind,
        target_id=member.id,
        display_name=display_name,
        span_start=span_start,
        span_end=span_end,
    )


def parse_mentions_from_text(text: str, members: list[Member], *, record: EventRecord) -> list[MessageMention]:
    if not text or "@" not in text:
        return []

    indexed = _member_index(members)
    found: list[MessageMention] = []
    seen_spans: set[tuple[int, int]] = set()

    for match in MENTION_TRIGGER_RE.finditer(text):
        start = match.start()
        remainder = text[start + 1 :]
        if not remainder:
            continue

        matched: MessageMention | None = None
        for name, member in indexed:
            if _is_exact_member_name_at(remainder, name):
                end = start + 1 + len(name)
                span = (start, end)
                if span in seen_spans:
                    matched = None
                    break
                seen_spans.add(span)
                matched = _mention_from_member(
                    member,
                    record=record,
                    display_name=name,
                    span_start=start,
                    span_end=end,
                )
                break

        if matched is None:
            token_match = re.match(r"([^\s@，,。.;；!?！？\n]{1,32})", remainder)
            if not token_match:
                continue
            token = token_match.group(1)
            if token.lower() in MANAGER_ALIASES and _is_exact_member_name_at(remainder, token):
                manager_member = next(
                    (m for m in members if _is_manager_member(m, record)),
                    None,
                )
                if manager_member is None:
                    continue
                end = start + 1 + len(token)
                span = (start, end)
                if span in seen_spans:
                    continue
                seen_spans.add(span)
                matched = _mention_from_member(
                    manager_member,
                    record=record,
                    display_name=token,
                    span_start=start,
                    span_end=end,
                )

        if matched is not None:
            found.append(matched)

    return found


def merge_mentions(
    *,
    text: str,
    members: list[Member],
    record: EventRecord,
    explicit: list[MessageMention],
) -> list[MessageMention]:
    if explicit:
        return list(explicit)
    return parse_mentions_from_text(text, members, record=record)


def collect_user_task_context(record: EventRecord) -> tuple[str, list[dict[str, str]]]:
    user_messages = [m for m in record.messages if isinstance(m, MessageUserText)]
    texts = [m.text for m in user_messages if m.text.strip()]
    latest = texts[-1] if texts else ""
    turns = [{"at": m.at, "text": m.text} for m in user_messages]
    return latest, turns


def _digital_mentions(mentions: list[MessageMention]) -> list[MessageMention]:
    return [m for m in mentions if m.target_kind != "user"]


def _primary_routing_mention(mentions: list[MessageMention]) -> MessageMention | None:
    digital = _digital_mentions(mentions)
    return digital[0] if digital else None


def _human_only_mentions(mentions: list[MessageMention]) -> bool:
    return bool(mentions) and all(m.target_kind == "user" for m in mentions)


def _paused_node_agent_id(record: EventRecord) -> str | None:
    run = record.workflow_runs[-1] if record.workflow_runs else None
    if run is None:
        return None
    paused_node_id = run.paused_node_id
    if not paused_node_id and record.pending_human_actions:
        paused_node_id = record.pending_human_actions[-1].get("nodeId")
    if not paused_node_id or record.workflow_spec is None:
        return None
    node = next((n for n in record.workflow_spec.nodes if n.id == paused_node_id), None)
    return node.agent_id if node else None


def resolve_user_message_route(
    record: EventRecord,
    mentions: list[MessageMention],
) -> ResolvedMessageTarget:
    if is_pre_execution_lifecycle(record.lifecycle):
        if _human_only_mentions(mentions):
            return ResolvedMessageTarget(
                primary=None,
                all_mentions=mentions,
                route="human_only",
                ignored_mentions=[],
            )
        ignored = [m for m in mentions if m.target_kind == "agent"]
        return ResolvedMessageTarget(
            primary=next((m for m in mentions if m.target_kind == "manager"), None),
            all_mentions=mentions,
            route="manager_planning",
            ignored_mentions=ignored,
        )

    if not is_post_execution_lifecycle(record.lifecycle):
        return ResolvedMessageTarget(
            primary=None,
            all_mentions=mentions,
            route="unsupported",
            ignored_mentions=[],
        )

    primary = _primary_routing_mention(mentions)
    if primary is None:
        if _human_only_mentions(mentions):
            return ResolvedMessageTarget(
                primary=None,
                all_mentions=mentions,
                route="human_only",
                ignored_mentions=[],
            )
        return ResolvedMessageTarget(
            primary=None,
            all_mentions=mentions,
            route="workflow_default",
            ignored_mentions=[],
        )

    if primary.target_kind == "manager":
        return ResolvedMessageTarget(
            primary=primary,
            all_mentions=mentions,
            route="unsupported",
            ignored_mentions=[],
        )

    paused_agent_id = _paused_node_agent_id(record)
    if paused_agent_id and primary.target_id == paused_agent_id:
        return ResolvedMessageTarget(
            primary=primary,
            all_mentions=mentions,
            route="workflow_default",
            ignored_mentions=[],
        )

    return ResolvedMessageTarget(
        primary=primary,
        all_mentions=mentions,
        route="direct_agent",
        ignored_mentions=[],
    )
