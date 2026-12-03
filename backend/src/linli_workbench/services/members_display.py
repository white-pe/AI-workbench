from __future__ import annotations

from sqlalchemy import select

from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.persistence.records import EventRecord
from linli_workbench.schemas.workbench import Member


async def _nick_names_for_users(user_ids: list[int]) -> dict[int, str]:
    if not user_ids:
        return {}
    factory = get_async_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(m.SysUserRow).where(m.SysUserRow.user_id.in_(user_ids))
        )
        rows = result.scalars().all()
    return {
        int(row.user_id): (row.nick_name or row.user_name or f"用户{row.user_id}")
        for row in rows
        if row.user_id is not None
    }


def _human_member(user_id: int, name: str, *, role: str) -> Member:
    return Member(
        id=f"u-{user_id}",
        name=name,
        role=role,
        tag="用户",
        online=None,
    )


async def members_for_api(record: EventRecord) -> list[Member]:
    """Merge creator, human collaborators, and catalog Manager/Agent members for API."""
    human_ids: list[int] = []
    if record.created_by_user_id is not None:
        human_ids.append(int(record.created_by_user_id))
    for uid in record.participant_user_ids:
        if uid not in human_ids:
            human_ids.append(int(uid))

    names = await _nick_names_for_users(human_ids)
    display: list[Member] = []

    owner_id = record.created_by_user_id
    if owner_id is not None:
        display.append(
            _human_member(
                int(owner_id),
                names.get(int(owner_id), f"用户{owner_id}"),
                role="创建者",
            )
        )

    for uid in record.participant_user_ids:
        if owner_id is not None and int(uid) == int(owner_id):
            continue
        display.append(
            _human_member(
                int(uid),
                names.get(int(uid), f"用户{uid}"),
                role="协作者",
            )
        )

    display.extend(record.members)
    return display
