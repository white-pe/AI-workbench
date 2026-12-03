from __future__ import annotations

import re

from linli_workbench.domain.agent_protocol import AgentResult
from linli_workbench.domain.workflow_spec import ProtocolUserMention, WorkflowNode
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import MessageMention
from linli_workbench.services.session_users_prompt import (
    session_human_member_ids,
    session_users_for_prompt,
)


async def session_user_name_by_id(record: EventRecord) -> dict[str, str]:
    users = await session_users_for_prompt(record)
    return {str(item["id"]): str(item["name"]) for item in users}


def protocol_mention_to_message_mention(
    item: ProtocolUserMention,
    *,
    name_by_id: dict[str, str],
) -> MessageMention:
    display = (item.display_name or "").strip() or name_by_id.get(item.target_id) or item.target_id
    return MessageMention(
        targetKind="user",
        targetId=item.target_id,
        displayName=display,
    )


def dedupe_mentions(*groups: list[MessageMention]) -> list[MessageMention]:
    seen: set[str] = set()
    result: list[MessageMention] = []
    for group in groups:
        for mention in group:
            key = mention.target_id
            if key in seen:
                continue
            seen.add(key)
            result.append(mention)
    return result


def filter_valid_human_mentions(
    mentions: list[MessageMention],
    record: EventRecord,
) -> list[MessageMention]:
    allowed = session_human_member_ids(record)
    valid: list[MessageMention] = []
    for mention in mentions:
        if mention.target_kind != "user":
            continue
        if mention.target_id not in allowed:
            continue
        valid.append(mention)
    return valid


_AT_NAME_RE = re.compile(r"@([^\s@]+)")


def enrich_mentions_from_at_text(
    mentions: list[MessageMention],
    *,
    texts: list[str],
    name_by_id: dict[str, str],
) -> list[MessageMention]:
    """Map @昵称 in agent prose/structuredData to session participants by display name."""
    id_by_name = {name: member_id for member_id, name in name_by_id.items() if name}
    seen_ids = {mention.target_id for mention in mentions}
    enriched = list(mentions)

    for raw in texts:
        if not raw:
            continue
        for match in _AT_NAME_RE.finditer(raw):
            name = match.group(1).strip()
            if not name:
                continue
            member_id = id_by_name.get(name)
            if member_id is None or member_id in seen_ids:
                continue
            seen_ids.add(member_id)
            enriched.append(
                MessageMention(
                    targetKind="user",
                    targetId=member_id,
                    displayName=name,
                )
            )
    return enriched


async def collect_node_completion_mentions(
    *,
    record: EventRecord,
    node: WorkflowNode,
    parsed_result: AgentResult | None,
    run_notified_node_ids: list[str] | None,
) -> list[MessageMention]:
    """Merge agent_result mentions with spec node mentions; spec only if not yet notified this run."""
    name_by_id = await session_user_name_by_id(record)

    from_result: list[MessageMention] = []
    if parsed_result is not None and parsed_result.mentions:
        from_result = [
            protocol_mention_to_message_mention(item, name_by_id=name_by_id)
            for item in parsed_result.mentions
        ]

    from_spec: list[MessageMention] = []
    already_notified = set(run_notified_node_ids or [])
    if node.id not in already_notified and node.mentions:
        from_spec = [
            protocol_mention_to_message_mention(item, name_by_id=name_by_id)
            for item in node.mentions
        ]

    merged = dedupe_mentions(from_result, from_spec)

    if parsed_result is not None:
        extra_texts = [parsed_result.summary or ""]
        structured = parsed_result.structuredData or {}
        if isinstance(structured, dict):
            for value in structured.values():
                if isinstance(value, str):
                    extra_texts.append(value)
        merged = enrich_mentions_from_at_text(
            merged,
            texts=extra_texts,
            name_by_id=name_by_id,
        )

    return filter_valid_human_mentions(merged, record)
