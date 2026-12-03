from __future__ import annotations

from sqlalchemy import select

from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.records import EventRecord

_SESSION_USER_REMARK_MAX = 200


def _truncate_remark(text: str | None) -> str:
    if not text or not str(text).strip():
        return ""
    cleaned = str(text).strip()
    if len(cleaned) <= _SESSION_USER_REMARK_MAX:
        return cleaned
    return cleaned[: _SESSION_USER_REMARK_MAX - 1] + "…"


def _build_description(*, role: str, remark: str) -> str:
    remark = _truncate_remark(remark)
    if remark:
        return f"{role}；{remark}"
    return role


async def session_users_for_prompt(record: EventRecord) -> list[dict[str, str]]:
    """Humans in the event (creator + participants) for agent/manager prompts."""
    human_ids: list[int] = []
    if record.created_by_user_id is not None:
        human_ids.append(int(record.created_by_user_id))
    for uid in record.participant_user_ids:
        if uid not in human_ids:
            human_ids.append(int(uid))

    if not human_ids:
        return []

    factory = get_async_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(m.SysUserRow).where(m.SysUserRow.user_id.in_(human_ids))
        )
        rows = {int(row.user_id): row for row in result.scalars().all() if row.user_id is not None}

    owner_id = record.created_by_user_id
    entries: list[dict[str, str]] = []

    if owner_id is not None:
        uid = int(owner_id)
        row = rows.get(uid)
        name = (
            (row.nick_name or row.user_name or f"用户{uid}")
            if row is not None
            else f"用户{uid}"
        )
        remark = row.remark if row is not None else None
        entries.append(
            {
                "id": f"u-{uid}",
                "name": name,
                "description": _build_description(role="创建者", remark=remark or ""),
            }
        )

    for uid in record.participant_user_ids:
        if owner_id is not None and int(uid) == int(owner_id):
            continue
        uid_int = int(uid)
        row = rows.get(uid_int)
        name = (
            (row.nick_name or row.user_name or f"用户{uid_int}")
            if row is not None
            else f"用户{uid_int}"
        )
        remark = row.remark if row is not None else None
        entries.append(
            {
                "id": f"u-{uid_int}",
                "name": name,
                "description": _build_description(role="协作者", remark=remark or ""),
            }
        )

    return entries


def session_human_member_ids(record: EventRecord) -> set[str]:
    """Member ids (u-{userId}) for mention validation."""
    ids: set[str] = set()
    if record.created_by_user_id is not None:
        ids.add(f"u-{int(record.created_by_user_id)}")
    for uid in record.participant_user_ids:
        ids.add(f"u-{int(uid)}")
    return ids
